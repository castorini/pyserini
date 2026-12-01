import importlib
import subprocess
import sys
import tempfile
import unittest
from argparse import Namespace
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import patch

import yaml

base = importlib.import_module('pyserini.2cr._base')
mrtydi = importlib.import_module('pyserini.2cr.mrtydi')


class TestMrtydi(unittest.TestCase):
    def args(self, **kwargs):
        values = dict(all=False, condition='bm25.ar', directory='',
                      dry_run=False, skip_eval=False, print_commands=False)
        values.update(kwargs)
        return Namespace(**values)

    def test_topic_coverage(self):
        config = yaml.safe_load(base.read_file('mrtydi.yaml'))
        self.assertEqual(len(config['conditions']), 55)
        for condition in config['conditions']:
            with self.subTest(condition=condition['name']):
                self.assertEqual([topic['split'] for topic in condition['topics']],
                                 ['train', 'dev', 'test'])
                for topic in condition['topics']:
                    self.assertEqual(set(topic['metric_definitions']), {'MRR@100', 'R@100'})
                    self.assertEqual(topic['topic_key'], topic['eval_key'])

    def test_skip_eval_and_failed_retrieval(self):
        with redirect_stdout(StringIO()), patch.object(base.os.path, 'exists', return_value=False), \
                patch.object(base, 'run_command') as retrieve, \
                patch.object(base, 'run_eval_and_return_metric') as evaluate:
            mrtydi.run_conditions(self.args(skip_eval=True))
        self.assertEqual(retrieve.call_count, 3)
        self.assertTrue(all(call.kwargs['check'] for call in retrieve.call_args_list))
        evaluate.assert_not_called()
        with redirect_stdout(StringIO()), patch.object(base.os.path, 'exists', return_value=False), \
                patch.object(base, 'run_command', side_effect=subprocess.CalledProcessError(1, 'search')), \
                patch.object(base, 'run_eval_and_return_metric') as evaluate:
            with self.assertRaises(subprocess.CalledProcessError):
                mrtydi.run_conditions(self.args())
        evaluate.assert_not_called()

    def test_selection_and_per_topic_scores(self):
        output = StringIO()
        with redirect_stdout(output), patch.object(base.os.path, 'exists', return_value=True), \
                patch.object(base, 'run_command') as retrieve, \
                patch.object(base, 'run_eval_and_return_metric', return_value=0.1234) as evaluate:
            mrtydi.run_conditions(self.args())
        retrieve.assert_not_called()
        self.assertEqual(evaluate.call_count, 6)
        self.assertEqual({call.args[1] for call in evaluate.call_args_list},
                         {f'mrtydi-v1.1-arabic-{split}' for split in ('train', 'dev', 'test')})
        self.assertNotIn('Metric =', output.getvalue())
        self.assertIn('Total elapsed time:', output.getvalue())
        self.assertIn('0.123', output.getvalue())
        self.assertNotIn('# Running condition "bm25.bn"', output.getvalue())

    def test_dry_run_never_evaluates_existing_files(self):
        with redirect_stdout(StringIO()) as output, \
                patch.object(base.os.path, 'exists', return_value=True), \
                patch.object(base, 'run_command') as retrieve, \
                patch.object(base, 'run_eval_and_return_metric') as evaluate:
            mrtydi.run_conditions(self.args(dry_run=True, print_commands=True))
        retrieve.assert_not_called()
        evaluate.assert_not_called()
        self.assertIn('python -m pyserini.search.lucene', output.getvalue())

    def test_cli_and_report(self):
        result = subprocess.run([sys.executable, '-m', 'pyserini.2cr.mrtydi',
                                 '--condition', 'bm25.ar', '--dry-run'],
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / 'report.html'
            mrtydi.generate_report(self.args(output=str(output), directory='runs with spaces'))
            html = output.read_text()
            self.assertIn('mrtydi-v1.1-arabic-test', html)
            self.assertIn('run.mrtydi.bm25.ar.test.txt', html)
            self.assertNotIn('$topics', html)
