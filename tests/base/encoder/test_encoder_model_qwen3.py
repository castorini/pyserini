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

import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

import torch

from pyserini.encode.__main__ import init_encoder


class TestQwen3DocumentEncoder(unittest.TestCase):
    def setUp(self):
        self.model = Mock()
        self.model.return_value = SimpleNamespace(last_hidden_state=torch.zeros(1, 2, 4))
        self.model.to.return_value = self.model
        self.tokenizer = Mock()
        self.tokenizer.return_value = {
            'input_ids': torch.tensor([[2, 3]]),
            'attention_mask': torch.tensor([[1, 1]]),
        }
        for target, result in [('AutoModel', self.model), ('AutoTokenizer', self.tokenizer)]:
            patcher = patch(f'pyserini.encode._qwen3.{target}.from_pretrained', return_value=result)
            patcher.start()
            self.addCleanup(patcher.stop)

    def test_document_prefix(self):
        # The command line passes None when --prefix is not given.
        for prefix, expected in [(None, 'hello'), ('', 'hello'), ('passage: ', 'passage: hello')]:
            with self.subTest(prefix=prefix):
                encoder = init_encoder('test', 'qwen3', 'cpu', prefix=prefix)
                encoder.encode(['hello'])
                self.assertEqual(self.tokenizer.call_args.args[0], [expected])


if __name__ == '__main__':
    unittest.main()
