import json
import sys
import tempfile
import unittest
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import numpy as np
import torch
from PIL import Image

from pyserini.encode import AtomicQueryEncoder
from scripts.atomic.prepare_images import prepare_images


class TestAtomicQueryEncoder(unittest.TestCase):
    def test_openclip_text_batch(self):
        model = Mock()
        model.encode_text.side_effect = lambda tokens: tokens.float()
        clip = Mock()
        clip.create_model.return_value = model
        clip.get_tokenizer.return_value = lambda texts: torch.tensor([[len(t), 4] for t in texts])
        with patch.dict(sys.modules, open_clip=clip):
            encoder = AtomicQueryEncoder('ViT-L-14.laion2b_s32b_b82k')
        clip.create_model.assert_called_once_with(
            'ViT-L-14', pretrained='laion2b_s32b_b82k', device='cpu')
        clip.get_tokenizer.assert_called_once_with('ViT-L-14')
        result = encoder.encode_batch(['abc', ''])
        model.encode_text.assert_called_once()
        self.assertEqual(result.dtype, np.float32)
        np.testing.assert_allclose(result, [[0.6, 0.8], [0, 1]])
        np.testing.assert_array_equal(encoder.encode('abc'), result[0])

    def test_image_queries_keep_ids_and_order(self):
        def row(image_id, color):
            stream = BytesIO()
            image = Image.new('RGB', (6, 2), 'green')
            image.paste(color, (2, 0, 4, 2))
            image.save(stream, format='PNG')
            return {'image_id': image_id, 'image': {'bytes': stream.getvalue()}}

        model = Mock()
        model.encode_image.side_effect = lambda pixels: pixels.mean(dim=(2, 3))
        clip = Mock()
        clip.create_model.return_value = model
        clip.get_model_preprocess_cfg.return_value = {'size': (2, 2), 'mean': (0, 0, 0), 'std': (1, 1, 1)}
        with patch.dict(sys.modules, open_clip=clip):
            encoder = AtomicQueryEncoder('ViT-L-14.laion2b_s32b_b82k', multimodal=True)
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            prepare_images([row('b', 'red'), row('other', 'white'), row('a', 'blue')], ['a', 'b'], directory)
            topics = json.loads((directory / 'topics.json').read_text())
            self.assertEqual(set(topics), {'a', 'b'})
            result = encoder.encode_batch([topics[k]['title'] for k in sorted(topics)])
            np.testing.assert_array_equal(result, [[0, 0, 1], [1, 0, 0]])
            with self.assertRaises(FileNotFoundError):
                encoder.encode_batch([topics['a']['title'], str(directory / 'missing')])
            model.encode_image.assert_called_once()

    def test_incomplete_image_set_does_not_publish_topics(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            row = {'image_id': 'a', 'image': {'bytes': b'original'}}
            prepare_images([row], ['a'], directory)
            original = (directory / 'topics.json').read_bytes()
            row['image']['bytes'] = b'replacement'
            with self.assertRaisesRegex(ValueError, 'missing-id'):
                prepare_images([row], ['a', 'missing-id'], directory)
            self.assertEqual((directory / 'topics.json').read_bytes(), original)
            self.assertEqual((directory / 'a').read_bytes(), b'original')

    def test_blip_image_projection(self):
        from transformers import AutoImageProcessor, BlipForImageTextRetrieval

        with patch.object(BlipForImageTextRetrieval, 'from_pretrained') as load, \
                patch.object(AutoImageProcessor, 'from_pretrained') as processor:
            processor.return_value = SimpleNamespace(
                crop_size=None, size={'height': 2, 'width': 2}, image_mean=[0] * 3, image_std=[1] * 3)
            model = load.return_value.to.return_value
            model.vision_model.return_value = SimpleNamespace(
                last_hidden_state=torch.tensor([[[4., 3.], [0., 0.]]]))
            model.vision_proj.side_effect = lambda x: x.flip(-1)
            encoder = AtomicQueryEncoder('Salesforce.blip-itm-base-coco', multimodal=True)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'image.png'
            Image.new('RGB', (4, 2)).save(path)
            np.testing.assert_allclose(encoder.encode(path), [0.6, 0.8])

    def test_transformers_text_projections(self):
        from transformers import AutoTokenizer, BlipForImageTextRetrieval, CLIPModel, FlavaModel

        states = torch.tensor([[[3., 4.], [9., 9.]]])
        for name, cls in [('Salesforce.blip-itm-base-coco', BlipForImageTextRetrieval),
                          ('openai.clip-vit-base-patch32', CLIPModel), ('facebook.flava-full', FlavaModel)]:
            with self.subTest(model=name), patch.object(cls, 'from_pretrained') as load, \
                    patch.object(AutoTokenizer, 'from_pretrained') as tokenizer:
                model = load.return_value.to.return_value
                tokenizer.return_value.return_value.to.return_value = {'input_ids': torch.ones(1, 77)}
                if cls is BlipForImageTextRetrieval:
                    model.text_encoder.return_value = SimpleNamespace(last_hidden_state=states.flip(-1))
                    model.text_proj.side_effect = lambda x: x.flip(-1)
                else:
                    projected = states if cls is FlavaModel else states[:, 0]
                    model.get_text_features.return_value = SimpleNamespace(pooler_output=projected)
                encoder = AtomicQueryEncoder(name)
                np.testing.assert_allclose(encoder.encode('topic'), [0.6, 0.8])
                load.assert_called_once_with(name.replace('.', '/'))
                tokenizer.return_value.assert_called_once_with(
                    ['topic'], max_length=77, padding='max_length', truncation=True,
                    return_token_type_ids=False, return_tensors='pt')
