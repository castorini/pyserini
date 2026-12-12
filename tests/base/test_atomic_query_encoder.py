import sys
import unittest
from unittest.mock import Mock, patch

import numpy as np
import torch

from pyserini.encode._atomic import AtomicQueryEncoder


class TestAtomicQueryEncoder(unittest.TestCase):
    def test_openclip_text_batch(self):
        model = Mock()
        model.encode_text.side_effect = lambda tokens: tokens.float()
        clip = Mock()
        clip.create_model_and_transforms.return_value = model, None, None
        clip.get_tokenizer.return_value = lambda texts: torch.tensor([[len(t), 4] for t in texts])
        with patch.dict(sys.modules, open_clip=clip):
            encoder = AtomicQueryEncoder('ViT-L-14.laion2b_s32b_b82k')
        clip.create_model_and_transforms.assert_called_once_with(
            'ViT-L-14', pretrained='laion2b_s32b_b82k', device='cpu')
        clip.get_tokenizer.assert_called_once_with('ViT-L-14')
        result = encoder.encode_batch(['abc', ''])
        model.encode_text.assert_called_once()
        self.assertEqual(result.dtype, np.float32)
        np.testing.assert_allclose(result, [[0.6, 0.8], [0, 1]])
        np.testing.assert_array_equal(encoder.encode('abc'), result[0])
