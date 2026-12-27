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
from typing import List, Dict
from unittest.mock import Mock

from pyserini.encode import AutoQueryEncoder
from pyserini.search.faiss import DenseSearchResult, FaissSearcher
from pyserini.search.hybrid import HybridSearcher
from pyserini.search.lucene import LuceneSearcher


class TestHybridSearch(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.s_index_name = 'beir-v1.0.0-arguana.flat'
        cls.d_searcher_name = 'facebook/contriever-msmarco'
        cls.d_index_name = 'beir-v1.0.0-arguana.contriever-msmarco'
        
        cls.s_searcher = LuceneSearcher.from_prebuilt_index(f'{cls.s_index_name}')
        cls.d_encoder = AutoQueryEncoder(cls.d_searcher_name, pooling='mean', l2_norm=False)
        cls.d_searcher = FaissSearcher.from_prebuilt_index(f'{cls.d_index_name}', cls.d_encoder)
        cls.searcher = HybridSearcher(cls.d_searcher, cls.s_searcher)

    def test_hybrid_searcher(self):
        hits = self.searcher.search('information retrieval')
        self.assertTrue(isinstance(hits, List))
        self.assertEqual(hits[0].docid, 'test-digital-freedoms-aihbiahr-con03b')
        self.assertAlmostEqual(hits[0].score, 1.440788245201111, places=5)
    
    def test_hybrid_searcher_batch(self):
        hits = self.searcher.batch_search(['information retrieval', 'search'], ['q1', 'q2'], threads=1)
        self.assertTrue(isinstance(hits, Dict))

        self.assertTrue(isinstance(hits['q1'], List))
        self.assertEqual(hits['q1'][0].docid, 'test-digital-freedoms-aihbiahr-con03b')
        self.assertAlmostEqual(hits['q1'][0].score, 1.440788245201111, places=5)

        self.assertTrue(isinstance(hits['q2'], List))
        self.assertEqual(hits['q2'][0].docid, 'test-digital-freedoms-piidfaihbg-pro01a')
        self.assertAlmostEqual(hits['q2'][0].score, 1.4042499542236329, places=5)


class TestHybridResults(unittest.TestCase):
    def test_search_breaks_fused_score_ties_before_cutoff(self):
        dense, sparse = Mock(), Mock()
        # Opposing rankings give all 16 contenders the same combined score.
        dense.search.return_value = [DenseSearchResult('winner', 17)] + [
            DenseSearchResult(f'd{i:02}', i) for i in range(16, 0, -1)
        ]
        sparse.search.return_value = [DenseSearchResult('winner', 17)] + [
            DenseSearchResult(f'd{i:02}', 17 - i) for i in range(1, 17)
        ]
        hits = HybridSearcher(dense, sparse).search('query', k0=17, k=5, alpha=1.0)

        self.assertEqual([hit.docid for hit in hits], ['winner', 'd01', 'd02', 'd03', 'd04'])
        self.assertEqual([hit.score for hit in hits], [34, 17, 17, 17, 17])

    def test_batch_search_breaks_normalized_ties_across_disjoint_hits(self):
        dense, sparse = Mock(), Mock()
        dense.batch_search.return_value = {'q': [DenseSearchResult(f'd{i}', 3.0) for i in (7, 5, 3, 1)]}
        sparse.batch_search.return_value = {'q': [DenseSearchResult(f'd{i}', 9.0) for i in (8, 6, 4, 2)]}
        hits = HybridSearcher(dense, sparse).batch_search(
            ['query'], ['q'], k0=4, k=4, normalization=True, weight_on_dense=True
        )

        self.assertEqual([hit.docid for hit in hits['q']], ['d1', 'd2', 'd3', 'd4'])
        self.assertEqual([hit.score for hit in hits['q']], [0.0] * 4)

    def test_normalization_with_equal_sparse_scores(self):
        dense = [DenseSearchResult('d1', 0.9), DenseSearchResult('d2', 0.5)]
        sparse = [DenseSearchResult('d2', 7.0)]

        hits = HybridSearcher._hybrid_results(dense, sparse, alpha=0.1, k=10, normalization=True)

        self.assertEqual([hit.docid for hit in hits], ['d1', 'd2'])
        self.assertAlmostEqual(hits[0].score, 0.5)
        self.assertAlmostEqual(hits[1].score, -0.5)


if __name__ == '__main__':
    unittest.main()
