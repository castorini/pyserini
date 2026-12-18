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

import subprocess
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path
from urllib.request import urlretrieve


class TestNFCorpus(unittest.TestCase):
    def test_sparse_retrieval(self):
        resources = Path(__file__).resolve().parents[1] / 'resources'
        queries = resources / 'nfcorpus-queries.tsv'
        qrels = resources / 'nfcorpus-qrels.tsv'
        tmp = Path(self.enterContext(tempfile.TemporaryDirectory()))
        index_url = 'https://github.com/castorini/anserini-data/raw/master/NFCorpus/lucene.nfcorpus.tar.gz'
        archive = tmp / 'index.tar.gz'

        urlretrieve(index_url, archive)
        with tarfile.open(archive) as tarball:
            tarball.extractall(tmp / 'index', filter='data')
        index = tmp / 'index' / 'lucene.nfcorpus'
        run_file = tmp / 'run.txt'

        subprocess.run([
            sys.executable, '-m', 'pyserini.search.lucene',
            '--index', index,
            '--topics', queries,
            '--output', run_file,
            '--batch', '32', '--threads', '4',
            '--hits', '10', '--bm25',
        ], check=True)

        results = subprocess.check_output([
            sys.executable, '-m', 'pyserini.eval.trec_eval', '-c', '-m', 'ndcg_cut.10', qrels, run_file,
        ], text=True)

        ndcg_line = results.splitlines()[-1]
        ndcg_score = float(ndcg_line.split('\t')[-1])
        self.assertAlmostEqual(ndcg_score, 0.3405, places=5)


if __name__ == '__main__':
    unittest.main()
