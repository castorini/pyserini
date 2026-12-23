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
import runpy
import sys
import tempfile
import unittest
from unittest.mock import patch, MagicMock

from pyserini.query_iterator import DefaultQueryIterator
from pyserini.search._base import get_bright_excluded_ids


class TestRemoveQuery(unittest.TestCase):
    """--remove-query with integer topic ids and the default batch size."""

    def run_cli(self, module, searcher_class, *args):
        topics = DefaultQueryIterator({318: {'title': 'how do magnets work'}})
        hits = [MagicMock(docid='318', score=9.0), MagicMock(docid='317', score=5.0)]
        with tempfile.TemporaryDirectory() as tmp_dir:
            output = os.path.join(tmp_dir, 'run.txt')
            argv = [module, '--index', tmp_dir, '--topics', 'unused', '--output', output, '--remove-query', *args]
            with patch.object(sys, 'argv', argv), \
                    patch('pyserini.query_iterator.get_query_iterator', return_value=topics), \
                    patch(searcher_class) as searcher:
                searcher.return_value.search.return_value = hits
                runpy.run_module(module, run_name='__main__')
            with open(output) as f:
                return [line.split()[2] for line in f]

    def test_lucene(self):
        docids = self.run_cli('pyserini.search.lucene.__main__', 'pyserini.search.lucene._searcher.LuceneSearcher')
        self.assertEqual(docids, ['317'])

    def test_faiss(self):
        with patch('pyserini.encode.QueryEncoder.load_encoded_queries'):
            docids = self.run_cli('pyserini.search.faiss.__main__', 'pyserini.search.faiss._searcher.FaissSearcher',
                                  '--encoded-queries', 'unused')
        self.assertEqual(docids, ['317'])


class TestGetBrightExcludedIds(unittest.TestCase):
    """Tests for get_bright_excluded_ids (BRIGHT query excluded_ids loading)."""

    def test_non_bright_index_returns_empty_dict(self):
        result = get_bright_excluded_ids("msmarco-v1-passage")
        self.assertEqual(result, {})

    def test_bright_other_splits_returns_empty_dict(self):
        """BRIGHT splits like biology/robotics don't use excluded_ids; only aops/leetcode/theoremqa-questions do."""
        result = get_bright_excluded_ids("bright-biology")
        self.assertEqual(result, {})

    def test_bright_aops_returns_mapping(self):
        with patch("datasets.load_dataset") as mock_load:
            mock_split = [
                {"id": "q1", "excluded_ids": ["d1", "d2"]},
                {"id": "q2", "excluded_ids": ["d3"]},
            ]
            mock_load.return_value = MagicMock(__getitem__=lambda self, k: mock_split)
            result = get_bright_excluded_ids("bright-aops")
        self.assertEqual(result, {"q1": ["d1", "d2"], "q2": ["d3"]})

    def test_bright_leetcode_returns_mapping(self):
        with patch("datasets.load_dataset") as mock_load:
            mock_split = [{"id": "a", "excluded_ids": []}]
            mock_load.return_value = MagicMock(__getitem__=lambda self, k: mock_split)
            result = get_bright_excluded_ids("bright-leetcode")
        self.assertEqual(result, {"a": []})

    def test_bright_theoremqa_questions_returns_mapping(self):
        with patch("datasets.load_dataset") as mock_load:
            mock_split = [{"id": "t1", "excluded_ids": ["doc_x"]}]
            mock_load.return_value = MagicMock(__getitem__=lambda self, k: mock_split)
            result = get_bright_excluded_ids("bright-theoremqa-questions")
        self.assertEqual(result, {"t1": ["doc_x"]})
