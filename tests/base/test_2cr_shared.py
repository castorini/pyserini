import importlib
import subprocess
import sys
import unittest
from contextlib import redirect_stdout
from io import StringIO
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

    @staticmethod
    def command(collection, condition, topic, directory):
        return 'run.txt', 'python retrieve --output run.txt'

    def test_execution_flags_and_command_printing(self):
        for dry_run, skip_eval in ((False, False), (True, False), (False, True)):
            for print_commands in (False, True):
                for existing in (False, True):
                    with self.subTest(dry_run=dry_run, skip_eval=skip_eval,
                                      print_commands=print_commands, existing=existing), \
                            redirect_stdout(StringIO()) as output, \
                            patch.object(base, 'read_file', return_value=self.config), \
                            patch.object(base.os.path, 'exists', return_value=existing), \
                            patch.object(base, 'run_command') as retrieve, \
                            patch.object(base, 'run_eval_and_return_metric', return_value=0.5) as evaluate:
                        base.run_conditions('test', self.command, str, condition='selected',
                                            dry_run=dry_run, skip_eval=skip_eval,
                                            print_commands=print_commands)
                        self.assertEqual(retrieve.call_count, int(not existing and not dry_run))
                        self.assertEqual(evaluate.call_count, int(existing and not dry_run and not skip_eval))
                        self.assertEqual('```bash' in output.getvalue(), print_commands)
                        self.assertNotIn('Running condition "other"', output.getvalue())
                        if dry_run:
                            self.assertIn('0.5000', output.getvalue())


class TestSharedCli(unittest.TestCase):
    def test_listing_and_dry_run(self):
        for name, condition in (('msmarco', 'bm25-doc-slim'), ('mrtydi', 'bm25.ar'),
                                ('miracl', 'bm25.ar'), ('ciral', 'bm25-qt.ha')):
            prefix = [sys.executable, '-m', f'pyserini.2cr.{name}']
            collection = 'msmarco-v2.1-doc' if name == 'msmarco' else name
            if name == 'msmarco':
                prefix += ['--collection', 'v2.1-doc']
            with self.subTest(runner=name):
                result = subprocess.run(prefix + ['--list-conditions'], capture_output=True, text=True)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(result.stdout.splitlines(), base.get_condition_names(f'{collection}.yaml'))
                result = subprocess.run(prefix + ['--condition', condition, '--dry-run'], capture_output=True, text=True)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn(f'Running condition "{condition}"', result.stdout)
                self.assertNotIn('```bash', result.stdout)
                self.assertNotIn('Metric =', result.stdout)
