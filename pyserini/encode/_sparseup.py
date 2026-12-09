# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at https://www.apache.org/licenses/LICENSE-2.0

import torch
from transformers import AutoModel, AutoTokenizer

from ._base import DocumentEncoder, QueryEncoder

class SparseUpEncoder:
    def __init__(self, model_name_or_path, device=None):
        device = device or ('cuda:0' if torch.cuda.is_available() and torch.cuda.is_bf16_supported() else 'cpu')
        self.model = AutoModel.from_pretrained(model_name_or_path, trust_remote_code=True,
                                               dtype=torch.bfloat16).to(device).eval()
        self.model._tokenizer = AutoTokenizer.from_pretrained(model_name_or_path)

    def _encode(self, text, kind, max_length=None):
        vector = self.model.encode([text.strip()], kind=kind, max_length=max_length)[0]
        impacts = torch.round(vector.float() * 16)
        indices = torch.where(impacts > 0)[0]
        return {f'v{i}': int(weight) for i, weight in zip(indices.tolist(), impacts[indices].tolist())}


class SparseUpQueryEncoder(SparseUpEncoder, QueryEncoder):
    """Encode unpruned SPARSEUP-v2 queries for scale-16 Lucene impact indexes."""

    def encode(self, text, max_length=None, **kwargs):
        return self._encode(text, 'query', max_length)


class SparseUpDocumentEncoder(SparseUpEncoder, DocumentEncoder):
    """Encode unpruned SPARSEUP-v2 documents for scale-16 Lucene impact indexes."""

    def __init__(self, model_name, device=None):
        super().__init__(model_name, device=device)

    def encode(self, texts, titles=None, max_length=None, **kwargs):
        texts = [texts] if isinstance(texts, str) else list(texts)
        if titles is not None:
            titles = [titles] if isinstance(titles, str) else list(titles)
            texts = [f'{title} {text}' if title else text for title, text in zip(titles, texts, strict=True)]
        return [self._encode(text, 'document', max_length) for text in texts]
