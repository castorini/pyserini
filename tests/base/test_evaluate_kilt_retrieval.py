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

from pyserini.eval.evaluate_kilt_retrieval import compute


class TestKiltRetrieval(unittest.TestCase):
    def test_duplicate_cutoffs_count_once(self):
        for size in (1, 3):
            with self.subTest(size=size):
                items = [
                    {'id': str(i), 'output': [{'provenance': [{'wikipedia_id': '1'}]}]}
                    for i in range(size)
                ]
                scores = compute(items, items, [1, '2', 2], ['wikipedia_id'])
                self.assertEqual(scores['precision@2'], 0.5)
                self.assertEqual(scores['recall@2'], 1.0)
                self.assertEqual(scores['success_rate@2'], 1.0)
                self.assertEqual(scores, compute(items, items, [1, 2], ['wikipedia_id']))
