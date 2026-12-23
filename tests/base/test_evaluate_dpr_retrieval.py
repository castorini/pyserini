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
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path

from pyserini.eval.evaluate_dpr_retrieval import evaluate_retrieval


class TestDprRetrieval(unittest.TestCase):
    def test_multiline_context(self):
        cases = [
            ({'text': 'Canada\nFirst line\nOttawa'}, '1.0000'),
            ({'text': 'Ottawa\nFirst line\nSecond line'}, '0.0000'),
            ({'text': 'Canada\nFirst line\nOttawa', 'has_answer': False}, '0.0000'),
        ]
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'retrieval.json'
            for context, expected in cases:
                with self.subTest(context=context):
                    path.write_text(json.dumps({'1': {'answers': ['Ottawa'], 'contexts': [context]}}))
                    with redirect_stdout(StringIO()) as output:
                        evaluate_retrieval(path, [1])
                    self.assertEqual(output.getvalue().strip(), f'Top1\taccuracy: {expected}')
