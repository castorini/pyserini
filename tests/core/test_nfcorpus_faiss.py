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

from pyserini.util import compare_trec_strings_with_tolerance


class TestNFCorpus(unittest.TestCase):
    def test_dense_retrieval(self):
        resources = Path(__file__).resolve().parents[1] / 'resources'
        queries = resources / 'nfcorpus-queries.tsv'
        qrels = resources / 'nfcorpus-qrels.tsv'
        tmp = Path(self.enterContext(tempfile.TemporaryDirectory()))
        index_url = 'https://github.com/castorini/anserini-data/raw/master/NFCorpus/faiss.nfcorpus.contriever-msmarco.tar.gz'
        archive = tmp / 'index.tar.gz'

        urlretrieve(index_url, archive)
        with tarfile.open(archive) as tarball:
            tarball.extractall(tmp / 'index', filter='data')
        index = next((tmp / 'index').iterdir())
        run_file = tmp / 'run.txt'

        subprocess.run([
            sys.executable, '-m', 'pyserini.search.faiss',
            '--encoder-class', 'contriever',
            '--encoder', 'facebook/contriever-msmarco',
            '--index', index,
            '--topics', queries,
            '--output', run_file,
            '--batch', '32', '--threads', '4',
            '--hits', '10',
        ], check=True)

        results = subprocess.check_output([
            sys.executable, '-m', 'pyserini.eval.trec_eval', '-c', '-m', 'ndcg_cut.10', qrels, run_file,
        ], text=True)

        ndcg_line = results.splitlines()[-1]
        ndcg_score = float(ndcg_line.split('\t')[-1])
        self.assertAlmostEqual(ndcg_score, 0.3622, places=5)

    def test_faiss_flat_dense_with_normalized_distances(self):
        expected_top10 = [
            "PLAIN-1008 Q0 MED-2036 1 0.776563 Faiss",
            "PLAIN-1008 Q0 MED-5135 2 0.775253 Faiss",
            "PLAIN-1008 Q0 MED-4694 3 0.774549 Faiss",
            "PLAIN-1008 Q0 MED-3865 4 0.773869 Faiss",
            "PLAIN-1008 Q0 MED-3316 5 0.771661 Faiss",
            "PLAIN-1008 Q0 MED-901 6 0.766057 Faiss",
            "PLAIN-1008 Q0 MED-4668 7 0.765507 Faiss",
            "PLAIN-1008 Q0 MED-3317 8 0.764854 Faiss",
            "PLAIN-1008 Q0 MED-5211 9 0.764642 Faiss",
            "PLAIN-1008 Q0 MED-2476 10 0.763486 Faiss",
        ]
        tmp = Path(self.enterContext(tempfile.TemporaryDirectory()))
        topics = tmp / 'beir-nfcorpus.tsv'
        topics.write_text('PLAIN-1008\tdeafness\n', encoding='utf-8')
        faiss_run_file = tmp / 'run.txt'

        subprocess.run([
            sys.executable, '-m', 'pyserini.search.faiss',
            '--encoder-class', 'auto',
            '--encoder', 'BAAI/bge-base-en-v1.5',
            '--l2-norm',
            '--pooling', 'cls',
            '--index', 'beir-v1.0.0-nfcorpus.bge-base-en-v1.5',
            '--topics', topics,
            '--output', faiss_run_file,
            '--batch', '128',
            '--threads', '16',
            '--query-prefix', 'Represent this sentence for searching relevant passages: ',
            '--hits', '10',
            '--remove-query',
            '--normalize-distances',
        ], check=True)

        faiss_results = faiss_run_file.read_text().splitlines()
        self.assertEqual(len(faiss_results), 10, "Faiss results should have 10 lines for PLAIN-1008")
        self.assertTrue(compare_trec_strings_with_tolerance(faiss_results, expected_top10), "Faiss results should match expected results within tolerance")


if __name__ == '__main__':
    unittest.main()
