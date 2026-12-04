import subprocess
import sys
import unittest


class TestBright(unittest.TestCase):
    def test_dataset_selection_and_query_prefix(self):
        result = subprocess.run([
            sys.executable, '-m', 'pyserini.2cr.bright',
            '--condition', 'reason-embed-qwen3-4b-0928', '--dataset', 'biology',
            '--dry-run', '--print-commands',
        ], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('--topics bright-biology-original', result.stdout)
        self.assertIn('Given a Biology post', result.stdout)
        self.assertIn('bright-biology run.bright.reason-embed-qwen3-4b-0928.biology.txt', result.stdout)
        self.assertNotIn('  - earth-science', result.stdout)
