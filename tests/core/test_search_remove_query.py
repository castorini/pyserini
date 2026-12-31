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


if __name__ == '__main__':
    unittest.main()
