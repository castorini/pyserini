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
from torch.nn.functional import normalize

from ._base import QueryEncoder


class AtomicQueryEncoder(QueryEncoder):
    """Encode AToMiC validation topics in the space of the prebuilt FAISS indexes."""

    def __init__(self, encoder_dir: str, device: str = 'cpu'):
        super().__init__()
        try:
            import open_clip
        except ImportError as e:
            raise ImportError('Install open-clip-torch to encode AToMiC OpenCLIP queries.') from e

        architecture, pretrained = encoder_dir.split('.')
        self.device = device
        self.model, _, self.transform = open_clip.create_model_and_transforms(
            architecture, pretrained=pretrained, device=device)
        self.tokenizer = open_clip.get_tokenizer(architecture)
        self.model.eval()
        self.has_model = True

    def encode(self, query):
        return self.encode_batch([query])[0]

    @torch.inference_mode()
    def encode_batch(self, queries):
        tokens = self.tokenizer(queries).to(self.device)
        features = self.model.encode_text(tokens)
        return normalize(features.float(), dim=-1).cpu().numpy()
