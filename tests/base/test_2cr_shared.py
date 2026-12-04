import importlib
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import patch

import yaml

base = importlib.import_module('pyserini.2cr._base')


class TestSharedRunner(unittest.TestCase):
    def setUp(self):
        self.config = yaml.safe_dump({'conditions': [
            {'name': name, 'display': name, 'topics': [{
                'display': 'test', 'topic_key': 'test-topics', 'eval_key': 'test-qrels',
                'metric_definitions': {'nDCG@10': '-c -m ndcg_cut.10'},
                'scores': [{'nDCG@10': 0.5}],
            }]} for name in ('selected', 'other')
        ]})

    def test_execution_flags_and_command_printing(self):
        # Each scenario exercises a distinct execution decision rather than a full cross-product.
        scenarios = [
            ('retrieve_and_evaluate', False, False, False),
            ('reuse_and_print', True, False, True),
            ('dry_run', False, True, False),
            ('dry_run_existing_and_print', True, True, True),
        ]
        for name, existing, dry_run, print_commands in scenarios:
            with self.subTest(scenario=name), tempfile.TemporaryDirectory() as directory:
                runfile = Path(directory) / 'run.txt'
                if existing:
                    runfile.touch()

                def command(collection, condition, topic, directory):
                    return str(runfile), f'python retrieve --output {runfile}'

                with redirect_stdout(StringIO()) as output, \
                        patch.object(base, 'read_file', return_value=self.config), \
                        patch.object(base, 'run_command', side_effect=lambda *a, **kw: runfile.touch()) as retrieve, \
                        patch.object(base, 'run_eval_and_return_metric', return_value=0.5) as evaluate:
                    base.run_conditions('test', command, str, condition='selected',
                                        dry_run=dry_run,
                                        print_commands=print_commands)
                self.assertEqual(retrieve.call_count, int(not existing and not dry_run))
                self.assertEqual(evaluate.call_count, int(not dry_run))
                self.assertEqual('```bash' in output.getvalue(), print_commands)
                self.assertNotIn('Running condition "other"', output.getvalue())
                if dry_run:
                    self.assertIn('0.5000', output.getvalue())
                else:
                    self.assertIn('0.5000 [OK]', output.getvalue())


class TestSharedCli(unittest.TestCase):
    def test_listing_and_dry_run(self):
        result = subprocess.run([
            sys.executable, '-m', 'pyserini.2cr.msmarco', '--collection', 'v2.1-doc', '--list-conditions',
        ], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('bm25-doc-slim', result.stdout.splitlines())

        for name, condition in [('mrtydi', 'bm25.ar'), ('miracl', 'bm25.ar'), ('ciral', 'bm25-qt.ha')]:
            with self.subTest(runner=name):
                result = subprocess.run([
                    sys.executable, '-m', f'pyserini.2cr.{name}', '--condition', condition, '--dry-run',
                ], capture_output=True, text=True)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn(f'Running condition "{condition}"', result.stdout)
