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
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from datasets import Dataset

from pyserini.eval import evaluate_wiki_ss_run


class TestEvaluateWikiSsRun(unittest.TestCase):
    def test_top_k_accuracy(self):
        queries = Dataset.from_dict({'query_id': [1, 2], 'answers': [['Ottawa'], ['Paris']]})
        texts = {'d1': 'Toronto is a city.', 'd2': 'Ottawa is the capital.', 'd3': 'Paris is the capital.'}
        docs = {docid: SimpleNamespace(raw=lambda text=text: json.dumps({'contents': text})) for docid, text in texts.items()}
        searcher = SimpleNamespace(doc=docs.get)
        # Query 1 is answered at rank 3, behind a docid missing from the index; query 2 at rank 1.
        run = '1 Q0 d1 1 3.0 dse\n1 Q0 missing 2 2.0 dse\n1 Q0 d2 3 1.0 dse\n2 Q0 d3 1 1.0 dse\n'
        with tempfile.TemporaryDirectory() as directory, \
                patch.object(evaluate_wiki_ss_run, 'load_dataset', return_value=queries), \
                patch.object(evaluate_wiki_ss_run.LuceneSearcher, 'from_prebuilt_index', return_value=searcher):
            run_file = Path(directory) / 'run.txt'
            run_file.write_text(run)
            for k, accuracy in [(1, 0.5), (3, 1.0)]:
                with self.subTest(k=k):
                    self.assertEqual(evaluate_wiki_ss_run.evaluate_wiki_ss_run(str(run_file), k), accuracy)


if __name__ == '__main__':
    unittest.main()
