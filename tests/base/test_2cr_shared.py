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
                        patch.object(base, 'run_eval_command', return_value=0.5) as evaluate:
                    base.run_conditions('test', command, condition='selected',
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

    def test_failed_retrieval_is_retried_before_evaluation(self):
        def command(collection, condition, topic, directory):
            path = str(Path(directory) / 'run.txt')
            return path, path

        def retrieve(path, **kwargs):
            Path(path).write_text('partial')
            raise subprocess.CalledProcessError(1, 'retrieve')

        with tempfile.TemporaryDirectory() as directory, redirect_stdout(StringIO()), \
                patch.object(base, 'read_file', return_value=self.config), \
                patch.object(base, 'run_command', side_effect=retrieve) as run, \
                patch.object(base, 'run_eval_command', return_value=0.5) as evaluate:
            runfile = Path(directory) / 'run.txt'
            with self.assertRaises(subprocess.CalledProcessError):
                base.run_conditions('test', command, condition='selected', directory=directory, stage_runfile=True)
            self.assertFalse(runfile.exists())
            evaluate.assert_not_called()

            run.side_effect = lambda path, **kwargs: Path(path).write_text('complete')
            base.run_conditions('test', command, condition='selected', directory=directory, stage_runfile=True)
            self.assertEqual(runfile.read_text(), 'complete')
            evaluate.assert_called_once()

    def test_score_labels(self):
        config = yaml.safe_load(self.config)
        topic = config['conditions'][0]['topics'][0]
        for expected, label in [(0.5, base.ok_str), (0.5001, base.okish_str), (0.5002, base.fail_str)]:
            with self.subTest(expected=expected):
                topic['scores'] = [{'nDCG@10': expected}]
                with redirect_stdout(StringIO()) as output, \
                        patch.object(base, 'read_file', return_value=yaml.safe_dump(config)), \
                        patch.object(base.os.path, 'exists', return_value=True), \
                        patch.object(base, 'run_eval_command', return_value=0.5):
                    base.run_conditions('test', lambda *args: ('run.txt', 'retrieve'), condition='selected')
                self.assertIn(f'0.5000 {label}', output.getvalue())
                if label == base.ok_str:
                    self.assertNotIn(' expected ', output.getvalue())
                else:
                    self.assertIn(f'{label} expected {expected:.4f}', output.getvalue())

    def test_custom_eval_command(self):
        def eval_command(topic, metric, runfile):
            return f'python evaluate --metric {metric} {runfile}'

        with redirect_stdout(StringIO()) as output, \
                patch.object(base, 'read_file', return_value=self.config), \
                patch.object(base.os.path, 'exists', return_value=True), \
                patch.object(base, 'run_eval_command', return_value=0.5) as evaluate:
            base.run_conditions('test', lambda *args: ('run.txt', 'retrieve'), condition='selected',
                                print_commands=True, get_eval_command=eval_command)
        evaluate.assert_called_once_with('python evaluate --metric nDCG@10 run.txt')
        self.assertIn('python evaluate --metric nDCG@10 run.txt', output.getvalue())


class TestSharedCli(unittest.TestCase):
    def test_listing_and_dry_run(self):
        result = subprocess.run([
            sys.executable, '-m', 'pyserini.2cr.msmarco', '--collection', 'v2.1-doc', '--list-conditions',
        ], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('bm25-doc-slim', result.stdout.splitlines())

        result = subprocess.run([
            sys.executable, '-m', 'pyserini.2cr.ciral', '--condition', 'bm25-qt.ha', '--dry-run',
        ], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('Running condition "bm25-qt.ha"', result.stdout)
