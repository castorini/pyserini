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

import subprocess
import sys
import unittest


class TestDse(unittest.TestCase):
    def test_condition_dry_run(self):
        result = subprocess.run([
            sys.executable, '-m', 'pyserini.2cr.dse',
            '--condition', 'dse',
            '--dry-run', '--print-commands',
        ], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('--index wiki-ss.dse', result.stdout)
        self.assertIn('python -m pyserini.eval.evaluate_wiki_ss_run --run-file run.dse.dse.wiki-ss-nq.txt --k 20',
                      result.stdout)
        self.assertIn('python -m pyserini.eval.trec_eval -c -m ndcg_cut.10 slidevqa run.dse.dse.slidevqa.txt',
                      result.stdout)


if __name__ == '__main__':
    unittest.main()
