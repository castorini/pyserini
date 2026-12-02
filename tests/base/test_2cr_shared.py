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
            ('retrieve_and_evaluate', False, False, False, False),
            ('reuse_and_print', True, False, False, True),
            ('dry_run', False, True, False, False),
            ('dry_run_existing_and_print', True, True, False, True),
            ('retrieve_without_evaluation', False, False, True, False),
        ]
        for name, existing, dry_run, skip_eval, print_commands in scenarios:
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
                                        dry_run=dry_run, skip_eval=skip_eval,
                                        print_commands=print_commands)
                self.assertEqual(retrieve.call_count, int(not existing and not dry_run))
                self.assertEqual(evaluate.call_count, int(not dry_run and not skip_eval))
                self.assertEqual('```bash' in output.getvalue(), print_commands)
                self.assertNotIn('Running condition "other"', output.getvalue())
                if dry_run:
                    self.assertIn('0.5000', output.getvalue())
                elif not skip_eval:
                    self.assertIn('0.5000 [OK]', output.getvalue())


class TestSharedCli(unittest.TestCase):
    def test_listing_and_dry_run(self):
        for name, condition in (('msmarco', 'bm25-doc-slim'), ('mrtydi', 'bm25.ar'),
                                ('miracl', 'bm25.ar'), ('ciral', 'bm25-qt.ha'), ('bright', 'bm25'), ('beir', 'bm25-flat')):
            prefix = [sys.executable, '-m', f'pyserini.2cr.{name}']
            collection = 'msmarco-v2.1-doc' if name == 'msmarco' else name
            if name == 'msmarco':
                prefix += ['--collection', 'v2.1-doc']
            with self.subTest(runner=name):
                result = subprocess.run(prefix + ['--list-conditions'], capture_output=True, text=True)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(result.stdout.splitlines(), base.get_condition_names(f'{collection}.yaml'))
                if name in ('beir', 'bright'):
                    continue  # Their focused CLI tests already cover dataset selection and command printing.
                result = subprocess.run(prefix + ['--condition', condition, '--dry-run'], capture_output=True, text=True)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn(f'Running condition "{condition}"', result.stdout)
                self.assertNotIn('```bash', result.stdout)
                self.assertNotIn('Metric =', result.stdout)
