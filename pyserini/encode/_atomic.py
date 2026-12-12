#
# Pyserini: Reproducible IR research with sparse and dense representations
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
# http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
#

import torch
from PIL import Image
from torch.nn.functional import normalize

from ._base import QueryEncoder


class AtomicQueryEncoder(QueryEncoder):
    """Encode AToMiC validation topics in the space of the prebuilt FAISS indexes."""

    def __init__(self, encoder_dir: str, device: str = 'cpu', multimodal: bool = False):
        super().__init__()
        self.device = device
        self.multimodal = multimodal
        family, checkpoint = encoder_dir.split('.', 1)
        if family.startswith('ViT-'):
            try:
                import open_clip
            except ImportError as e:
                raise ImportError('Install open-clip-torch to encode AToMiC OpenCLIP queries.') from e

            self.model = open_clip.create_model(family, pretrained=checkpoint, device=device)
            if multimodal:
                cfg = open_clip.get_model_preprocess_cfg(self.model)
                self.transform = self._image_transform(cfg['size'], cfg['mean'], cfg['std'])
            else:
                self.tokenizer = open_clip.get_tokenizer(family)
            self._encode_features = self._openclip_features
        else:
            from transformers import AutoImageProcessor, AutoTokenizer, BlipForImageTextRetrieval, CLIPModel, FlavaModel

            models = {'openai': CLIPModel, 'Salesforce': BlipForImageTextRetrieval, 'facebook': FlavaModel}
            if family not in models:
                raise ValueError(f'Unknown AToMiC encoder: {encoder_dir}')
            name = f'{family}/{checkpoint}'
            self.model = models[family].from_pretrained(name).to(device)
            self._encode_features = self._blip_features if family == 'Salesforce' else self._clip_flava_features
            if multimodal:
                processor = AutoImageProcessor.from_pretrained(name)
                size = getattr(processor, 'crop_size', None) or processor.size
                self.transform = self._image_transform(size['height'], processor.image_mean, processor.image_std)
            else:
                self.tokenizer = AutoTokenizer.from_pretrained(name)
        self.model.eval()
        self.has_model = True

    @staticmethod
    def _image_transform(size, mean, std):
        from torchvision import transforms

        # The cached vectors use tensor bicubic interpolation on the short edge
        # with the pre-torchvision 0.17 antialias setting.
        if isinstance(size, (tuple, list)):
            size = size[0]
        return transforms.Compose([
            transforms.ToTensor(),
            transforms.Resize(size, interpolation=transforms.InterpolationMode.BICUBIC, antialias=False),
            transforms.CenterCrop(size),
            transforms.Normalize(mean, std),
        ])

    def _openclip_features(self, queries):
        if self.multimodal:
            return self.model.encode_image(queries)
        return self.model.encode_text(self.tokenizer(queries).to(self.device))

    def _text_inputs(self, queries):
        return self.tokenizer(queries, padding='max_length', max_length=77, truncation=True,
                              return_token_type_ids=False, return_tensors='pt').to(self.device)

    def _blip_features(self, queries):
        if self.multimodal:
            states = self.model.vision_model(pixel_values=queries).last_hidden_state
            return self.model.vision_proj(states[:, 0])
        states = self.model.text_encoder(**self._text_inputs(queries)).last_hidden_state
        return self.model.text_proj(states[:, 0])

    def _clip_flava_features(self, queries):
        if self.multimodal:
            output = self.model.get_image_features(pixel_values=queries)
        else:
            output = self.model.get_text_features(**self._text_inputs(queries))
        # FLAVA projects every token, CLIP returns one projected vector per query.
        features = output.pooler_output
        return features[:, 0] if features.ndim == 3 else features

    def encode(self, query):
        return self.encode_batch([query])[0]

    @torch.inference_mode()
    def encode_batch(self, queries):
        if self.multimodal:
            images = []
            for path in queries:
                with Image.open(path) as image:
                    images.append(self.transform(image.convert('RGB')))
            queries = torch.stack(images).to(self.device)
        features = self._encode_features(queries)
        return normalize(features.float(), dim=-1).cpu().numpy()
