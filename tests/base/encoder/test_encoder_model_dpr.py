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

import json
import os
import pickle
import unittest
from unittest.mock import patch

from transformers import DPRQuestionEncoder, DPRQuestionEncoderTokenizer

from pyserini.encode import DprDocumentEncoder, DprQueryEncoder
from pyserini.encode._dpr import _load_dpr_tokenizer
from tests.base.encoder.utils import assert_encode_query_cli_output, assert_query_encoder_output


# For the first vector, there are minor macOS/Linux differences, so back off to 4 places
EXPECTED_VALUES = [(-0.39652, 0.25375, 4), (0.06198, -0.49947, 5)]


class TestEncodeDpr(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.resource_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', 'resources'))

    def test_dpr_doc_encoder(self):
        texts = []
        with open(os.path.join(self.resource_dir, 'simple_cacm_corpus.json')) as f:
            for line in f:
                line = json.loads(line)
                texts.append(line['contents'])

        encoder = DprDocumentEncoder('facebook/dpr-ctx_encoder-multiset-base', device='cpu')
        vectors = encoder.encode(texts[:3])
        self.assertAlmostEqual(vectors[0][0], -0.59793, places=5)
        self.assertAlmostEqual(vectors[0][-1], -0.13037, places=5)
        self.assertAlmostEqual(vectors[2][0], -0.30448, places=5)
        self.assertAlmostEqual(vectors[2][-1], 0.15168, places=5)

    def test_dpr_encode_query_cli(self):
        assert_encode_query_cli_output(self, 'dpr-nq-test', 'facebook/dpr-question_encoder-multiset-base', EXPECTED_VALUES)

    def test_dpr_query_encoder_direct(self):
        encoder = DprQueryEncoder('facebook/dpr-question_encoder-multiset-base', device='cpu')
        assert_query_encoder_output(self, 'dpr-nq-test', encoder, EXPECTED_VALUES)

    def test_dpr_single_nq_legacy_checkpoint(self):
        load = DPRQuestionEncoder.from_pretrained

        def reject_legacy_weights(*args, **kwargs):
            if kwargs.get('weights_only', True):
                raise pickle.UnpicklingError('checkpoint that is not in the zipfile format')
            return load(*args, **kwargs)

        with patch.object(DPRQuestionEncoder, 'from_pretrained', side_effect=reject_legacy_weights):
            encoder = DprQueryEncoder('facebook/dpr-question_encoder-single-nq-base', device='cpu')
            self.assertEqual(encoder.encode('What is the capital of Canada?').shape, (768,))

    def test_cased_dpr_tokenizer(self):
        tokenizer = _load_dpr_tokenizer(DPRQuestionEncoderTokenizer, 'castorini/mdpr-question-nq', clean_up_tokenization_spaces=True)
        # Cased mDPR checkpoints must preserve case for reproducible Mr.TyDi retrieval.
        tokens = tokenizer.tokenize('Je,nani alikuwa rais wa kwanza wa Uganda?')
        self.assertEqual(tokens[0], 'Je')
        self.assertEqual(tokens[-2], 'Uganda')

    def test_bengali_dpr_tokenizer(self):
        tokenizer = _load_dpr_tokenizer(DPRQuestionEncoderTokenizer, 'castorini/mdpr-question-nq', clean_up_tokenization_spaces=True)
        # Bengali mDPR tokenization must preserve legacy WordPiece decomposition.
        tokens = tokenizer.tokenize('১৯৮৮ সালে ঘূর্ণিঝড়ের কারণে বাংলাদেশের মোট ক্ষয়ক্ষতির পরিমান কত ?')
        self.assertIn('##ড়ে', tokens)
        self.assertIn('মোট', tokens)
        self.assertNotIn('[UNK]', tokens)


if __name__ == '__main__':
    unittest.main()
