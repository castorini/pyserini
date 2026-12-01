import importlib
import tempfile
import subprocess
import sys
import unittest
from argparse import Namespace
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import patch

import yaml

base = importlib.import_module('pyserini.2cr._base')
ciral = importlib.import_module('pyserini.2cr.ciral')


class TestCiral(unittest.TestCase):
    def args(self, **kwargs):
        values = dict(all=False, condition='bm25-qt.ha', directory='',
                      dry_run=False, skip_eval=False, print_commands=False)
        values.update(kwargs)
        return Namespace(**values)

    def test_pooled_topics_and_distinct_results(self):
        config = yaml.safe_load(base.read_file('ciral.yaml'))
        condition = config['conditions'][0]
        topics = condition['topics']
        self.assertEqual(topics[0]['topic_key'], topics[1]['topic_key'])
        self.assertEqual(topics[1]['eval_key'], 'ciral-v1.0-ha-test-a-pools')
        def evaluate(metric, key, *args, **kwargs):
            return 0.2 if key.endswith('pools') else 0.4
        with redirect_stdout(StringIO()) as output, patch.object(base.os.path, 'exists', return_value=True), \
                patch.object(base, 'run_eval_and_return_metric', side_effect=evaluate):
            base.run_conditions(self.args(collection='ciral', all=True), ciral.get_run_command,
                                          str, select_condition=lambda c: c['name'] == condition['name'])
        self.assertEqual(output.getvalue().count('0.4000'), 4)
        self.assertEqual(output.getvalue().count('0.2000'), 2)
        self.assertIn('  - test-a-pools', output.getvalue())


    def test_language_filtering(self):
        with redirect_stdout(StringIO()) as output, patch.object(base.os.path, 'exists', return_value=True), \
                patch.object(base, 'run_command') as retrieve, \
                patch.object(base, 'run_eval_and_return_metric', return_value=0.1234) as evaluate:
            ciral.run_conditions(self.args())
        retrieve.assert_not_called()
        self.assertEqual(evaluate.call_count, 6)
        self.assertTrue(all(call.args[1].startswith('ciral-v1.0-ha-') for call in evaluate.call_args_list))
        self.assertNotIn('Metric =', output.getvalue())
        self.assertIn('Total elapsed time:', output.getvalue())
        self.assertIn('0.1234', output.getvalue())

    def test_fusion_missing_inputs_and_dry_run(self):
        for dry_run in (False, True):
            with self.subTest(dry_run=dry_run), redirect_stdout(StringIO()) as output, \
                    patch.object(base.os.path, 'exists', return_value=False), \
                    patch.object(base, 'run_command') as retrieve, \
                    patch.object(base, 'run_eval_and_return_metric') as evaluate:
                ciral.run_conditions(self.args(condition='bm25-dt-afriberta-dpr-fusion.ha', dry_run=dry_run, print_commands=True))
            retrieve.assert_not_called()
            evaluate.assert_not_called()
            self.assertIn('python -m pyserini.fusion' if dry_run else 'Missing fusion input', output.getvalue())

    def test_reports(self):
        with tempfile.TemporaryDirectory() as directory:
            for split in ciral.all_splits:
                path = Path(directory) / f'{split}.html'
                ciral.generate_report(self.args(display_split=split, output=str(path)))
                html = path.read_text()
                self.assertIn(f'ciral-v1.0-ha-{split}', html)
                self.assertNotIn('${', html)
                if split == 'test-a-pools':
                    self.assertIn('--topics ciral-v1.0-ha-test-a-native', html)
                    self.assertNotIn('--topics ciral-v1.0-ha-test-a-pools', html)


class TestFlatConditionCli(unittest.TestCase):
    def test_listing_and_argument_validation(self):
        for name in ('mrtydi', 'miracl', 'ciral'):
            runner = importlib.import_module(f'pyserini.2cr.{name}')
            prefix = [sys.executable, '-m', f'pyserini.2cr.{name}']
            with self.subTest(runner=name):
                result = subprocess.run(prefix + ['--list-conditions'], capture_output=True, text=True)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(result.stdout.splitlines(), runner.get_condition_names())
                for arguments in ([], ['--condition', 'bm25'], ['--language', 'ar'],
                                  ['--all', '--condition', runner.get_condition_names()[0]]):
                    result = subprocess.run(prefix + arguments, capture_output=True, text=True)
                    self.assertEqual(result.returncode, 2, result.stderr)


class TestCommandPrinting(unittest.TestCase):
    def test_printing_is_independent_of_execution(self):
        for name, condition in (('msmarco', 'bm25-default'), ('mrtydi', 'bm25.ar'),
                                ('miracl', 'bm25.ar'), ('ciral', 'bm25-qt.ha')):
            runner = importlib.import_module(f'pyserini.2cr.{name}')
            for dry_run in (False, True):
                for print_commands in (False, True):
                    with self.subTest(runner=name, dry_run=dry_run, print_commands=print_commands):
                        args = Namespace(all=False, condition=condition, collection='msmarco-v1-passage',
                                         directory='', dry_run=dry_run, skip_eval=False,
                                         print_commands=print_commands)
                        with redirect_stdout(StringIO()) as output, \
                                patch.object(base.os.path, 'exists', return_value=True), \
                                patch.object(base, 'run_command') as retrieve, \
                                patch.object(base, 'run_eval_and_return_metric', return_value=0.5) as evaluate:
                            runner.run_conditions(args)
                        retrieve.assert_not_called()
                        self.assertEqual('```bash' in output.getvalue(), print_commands)
                        self.assertEqual('python -m pyserini.eval.trec_eval' in output.getvalue(), print_commands)
                        if dry_run:
                            evaluate.assert_not_called()
                        else:
                            self.assertGreater(evaluate.call_count, 0)
