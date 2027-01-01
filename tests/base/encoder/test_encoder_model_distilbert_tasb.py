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

import pickle
import unittest
from unittest.mock import patch

from transformers import AutoModel

from pyserini.encode import AutoQueryEncoder
from pyserini.encode._base import load_query_model
from tests.base.encoder.utils import assert_encode_query_cli_output, assert_query_encoder_output


# For the second vector, there are minor macOS/Linux differences, so back off to 4 places
EXPECTED_VALUES = [(0.18463, -0.08488, 5), (-0.28631, 0.20652, 4)]


class TestEncodeDistilBertTasB(unittest.TestCase):
    def test_distilbert_tas_b_encode_query_cli(self):
        assert_encode_query_cli_output(self, 'msmarco-passage-dev-subset', 'sebastian-hofstaetter/distilbert-dot-tas_b-b256-msmarco', EXPECTED_VALUES)

    def test_legacy_checkpoint(self):
        load = AutoModel.from_pretrained
        error = pickle.UnpicklingError('checkpoint that is not in the zipfile format')

        def reject_legacy_weights(*args, **kwargs):
            if kwargs.get('weights_only', True):
                raise error
            return load(*args, **kwargs)

        with patch.object(AutoModel, 'from_pretrained', side_effect=reject_legacy_weights):
            self.test_distilbert_tas_b_query_encoder_direct()

    def test_reject_unverified_checkpoint(self):
        error = pickle.UnpicklingError('checkpoint that is not in the zipfile format')
        with patch.object(AutoModel, 'from_pretrained', side_effect=error) as load, \
                patch('pyserini.encode._base.cached_file', return_value=__file__):
            with self.assertRaisesRegex(ValueError, 'unverified'):
                load_query_model(AutoModel, 'sebastian-hofstaetter/distilbert-dot-tas_b-b256-msmarco')
            load.assert_called_once()

    def test_distilbert_tas_b_query_encoder_direct(self):
        encoder = AutoQueryEncoder('sebastian-hofstaetter/distilbert-dot-tas_b-b256-msmarco', device='cpu')
        assert_query_encoder_output(self, 'msmarco-passage-dev-subset', encoder, EXPECTED_VALUES)


if __name__ == '__main__':
    unittest.main()
