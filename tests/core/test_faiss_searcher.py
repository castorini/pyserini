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

import os
import tempfile
import unittest

import faiss
import numpy as np

from pyserini.search.faiss import FaissSearcher


class TestFaissSearcherRemoveDups(unittest.TestCase):
    def test_remove_dups(self):
        with tempfile.TemporaryDirectory() as index_dir:
            index = faiss.IndexFlatIP(2)
            index.add(np.array([[3, 0], [2, 0], [1, 0]], dtype='float32'))
            faiss.write_index(index, os.path.join(index_dir, 'index'))
            with open(os.path.join(index_dir, 'docid'), 'w') as f:
                f.write('A\nA\nB\n')

            # The query is already a vector, so the encoder is not used.
            searcher = FaissSearcher(index_dir, object())
            query = np.array([[1, 0]], dtype='float32')

            for k in (3, 5):
                with self.subTest(k=k):
                    hits = searcher.search(query, k, remove_dups=True)
                    self.assertEqual([(hit.docid, float(hit.score)) for hit in hits], [('A', 3.0), ('B', 1.0)])


if __name__ == '__main__':
    unittest.main()
