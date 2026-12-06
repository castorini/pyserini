import subprocess
import sys
import unittest


class TestBright(unittest.TestCase):
    def test_query_prefix_across_datasets(self):
        result = subprocess.run([
            sys.executable, '-m', 'pyserini.2cr.bright',
            '--condition', 'reason-embed-qwen3-4b-0928',
            '--dry-run', '--print-commands',
        ], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('--topics bright-biology-original', result.stdout)
        self.assertIn('Given a Biology post', result.stdout)
        self.assertIn('bright-biology run.bright.reason-embed-qwen3-4b-0928.biology.txt', result.stdout)

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from datasets import Dataset

from pyserini.eval import evaluate_wiki_ss_run


class TestEvaluateWikiSsRun(unittest.TestCase):
    def test_top_k_accuracy(self):
        datasets = {
            'Tevatron/wiki-ss-nq': Dataset.from_dict({
                'query_id': [1, 2],
                'answers': [['Ottawa'], ['Paris']],
            }),
            'Tevatron/wiki-ss-corpus': Dataset.from_dict({
                'docid': ['d1', 'd2', 'd3'],
                'text': ['Toronto is a city.', 'Ottawa is the capital.', 'Paris is the capital.'],
            }),
        }
        # Query 1 is answered at rank 3, behind a docid missing from the corpus; query 2 at rank 1.
        run = '1 Q0 d1 1 3.0 dse\n1 Q0 missing 2 2.0 dse\n1 Q0 d2 3 1.0 dse\n2 Q0 d3 1 1.0 dse\n'
        with tempfile.TemporaryDirectory() as directory, \
                patch.object(evaluate_wiki_ss_run, 'load_dataset', side_effect=lambda name, split: datasets[name]):
            run_file = Path(directory) / 'run.txt'
            run_file.write_text(run)
            for k, accuracy in [(1, 0.5), (2, 0.5), (3, 1.0)]:
                with self.subTest(k=k):
                    self.assertEqual(evaluate_wiki_ss_run.evaluate_wiki_ss_run(str(run_file), k), accuracy)


if __name__ == '__main__':
    unittest.main()
