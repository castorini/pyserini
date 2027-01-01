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


class TestFaissSearcherScores(unittest.TestCase):
    docids = ['nearest', 'second', 'third', 'farthest']
    vectors = np.array([[1.0, 0.0], [0.8, 0.1], [0.3, 0.3], [-1.0, 0.0]], dtype='float32')
    query = np.array([[1.0, 0.0]], dtype='float32')

    def setUp(self):
        self.tmp_dir = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.tmp_dir.cleanup()

    def searcher(self, index):
        index.add(self.vectors)
        faiss.write_index(index, os.path.join(self.tmp_dir.name, 'index'))
        with open(os.path.join(self.tmp_dir.name, 'docid'), 'w') as f:
            f.write(''.join(f'{docid}\n' for docid in self.docids))
        return FaissSearcher(self.tmp_dir.name, None)

    def assert_hits(self, hits, scores):
        self.assertEqual([hit.docid for hit in hits], self.docids)
        np.testing.assert_allclose([hit.score for hit in hits], scores, rtol=1e-6)

    def check_all_search_paths(self, searcher, scores):
        self.assert_hits(searcher.search(self.query, k=4), scores)
        self.assert_hits(searcher.search(self.query, k=4, return_vector=True)[1], scores)
        self.assert_hits(searcher.batch_search(self.query, ['q1'], k=4)['q1'], scores)
        self.assert_hits(searcher.batch_search(self.query, ['q1'], k=4, return_vector=True)[1]['q1'], scores)

    def test_l2_scores_are_higher_for_better_hits(self):
        # Negated squared L2 distances.
        self.check_all_search_paths(self.searcher(faiss.IndexFlatL2(2)), [0.0, -0.05, -0.58, -4.0])

    def test_inner_product_scores_are_unchanged(self):
        self.check_all_search_paths(self.searcher(faiss.IndexFlatIP(2)), [1.0, 0.8, 0.3, -1.0])


if __name__ == '__main__':
    unittest.main()
