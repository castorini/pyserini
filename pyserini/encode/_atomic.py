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
        family, _, checkpoint = encoder_dir.partition('.')
        if not checkpoint:
            raise ValueError(f'Expected an AToMiC model and checkpoint, got {encoder_dir!r}')
        if family.startswith('ViT-'):
            try:
                import open_clip
            except ModuleNotFoundError as e:
                if e.name != 'open_clip':
                    raise
                raise ImportError('Install pyserini[optional] to encode AToMiC OpenCLIP queries.') from e

            self.model = open_clip.create_model(family, pretrained=checkpoint, device=device)
            if multimodal:
                cfg = open_clip.get_model_preprocess_cfg(self.model)
                self.transform = self._image_transform(cfg['size'], cfg['mean'], cfg['std'])
            else:
                self.tokenizer = open_clip.get_tokenizer(family)
            self.family = 'open_clip'
        else:
            from transformers import AutoImageProcessor, AutoTokenizer, BlipForImageTextRetrieval, CLIPModel, FlavaModel

            models = {'openai': CLIPModel, 'Salesforce': BlipForImageTextRetrieval, 'facebook': FlavaModel}
            if family not in models:
                raise ValueError(f'Unknown AToMiC encoder: {encoder_dir}')
            name = f'{family}/{checkpoint}'
            self.model = models[family].from_pretrained(name).to(device)
            self.family = family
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

    def _text_features(self, texts):
        if self.family == 'open_clip':
            return self.model.encode_text(self.tokenizer(texts).to(self.device))

        inputs = self.tokenizer(
            texts, padding='max_length', max_length=77, truncation=True,
            return_token_type_ids=False, return_tensors='pt',
        ).to(self.device)
        if self.family == 'Salesforce':
            states = self.model.text_encoder(**inputs).last_hidden_state
            return self.model.text_proj(states[:, 0])
        return self._projected_features(self.model.get_text_features(**inputs))

    def _image_features(self, paths):
        images = []
        for path in paths:
            with Image.open(path) as image:
                images.append(self.transform(image.convert('RGB')))
        pixels = torch.stack(images).to(self.device)
        if self.family == 'open_clip':
            return self.model.encode_image(pixels)
        if self.family == 'Salesforce':
            states = self.model.vision_model(pixel_values=pixels).last_hidden_state
            return self.model.vision_proj(states[:, 0])
        return self._projected_features(self.model.get_image_features(pixel_values=pixels))

    @staticmethod
    def _projected_features(output):
        # FLAVA projects every token, CLIP returns one projected vector per query.
        features = getattr(output, 'pooler_output', output)
        return features[:, 0] if features.ndim == 3 else features

    def encode(self, query):
        return self.encode_batch([query])[0]

    @torch.inference_mode()
    def encode_batch(self, queries):
        features = self._image_features(queries) if self.multimodal else self._text_features(queries)
        return normalize(features.float(), dim=-1).cpu().numpy()
