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
miracl = importlib.import_module('pyserini.2cr.miracl')


class TestMiracl(unittest.TestCase):
    def args(self, **kwargs):
        values = dict(all=False, condition='bm25.ar', directory='',
                      dry_run=False, skip_eval=False, print_commands=False)
        values.update(kwargs)
        return Namespace(**values)

    def test_topic_coverage(self):
        config = yaml.safe_load(base.read_file('miracl.yaml'))
        for condition in config['conditions']:
            with self.subTest(condition=condition['name']):
                dev_only = (condition['language'] in ('de', 'yo')
                            or condition['name'].startswith('mdpr-tied-pft-msmarco-ft-miracl.'))
                splits = ['dev'] if dev_only else ['train', 'dev']
                self.assertEqual([topic['split'] for topic in condition['topics']], splits)
                for topic in condition['topics']:
                    self.assertEqual(topic['topic_key'], f'miracl-v1.0-{condition["language"]}-{topic["split"]}')
                    self.assertEqual(topic['topic_key'], topic['eval_key'])

    def test_selection_and_per_topic_scores(self):
        with redirect_stdout(StringIO()) as output, patch.object(base.os.path, 'exists', return_value=True), \
                patch.object(base, 'run_command') as retrieve, \
                patch.object(base, 'run_eval_and_return_metric', return_value=0.1234) as evaluate:
            miracl.run_conditions(self.args())
        retrieve.assert_not_called()
        self.assertEqual(evaluate.call_count, 4)
        self.assertEqual({call.args[1] for call in evaluate.call_args_list},
                         {'miracl-v1.0-ar-train', 'miracl-v1.0-ar-dev'})
        self.assertNotIn('Metric =', output.getvalue())
        self.assertIn('Total elapsed time:', output.getvalue())
        self.assertIn('0.123', output.getvalue())
        self.assertNotIn('# Running condition "bm25.bn"', output.getvalue())

    def test_fusion_dependencies(self):
        for missing in ('bm25', 'mdpr', None):
            def exists(path):
                if 'hybrid' in path:
                    return False
                return missing is None or f'run.miracl.{missing}' not in path

            with self.subTest(missing=missing), redirect_stdout(StringIO()) as output, \
                    patch.object(base.os.path, 'exists', side_effect=exists), \
                    patch.object(base, 'run_command') as retrieve, \
                    patch.object(base, 'run_eval_and_return_metric') as evaluate:
                miracl.run_conditions(self.args(condition='bm25-mdpr-tied-pft-msmarco-hybrid.ar', skip_eval=True))
            self.assertEqual(retrieve.call_count, 2 if missing is None else 0)
            evaluate.assert_not_called()
            if missing:
                self.assertIn('Missing ', output.getvalue())
            else:
                command = retrieve.call_args.args[0]
                self.assertIn('run.miracl.bm25.ar.dev.txt', command)
                self.assertIn('run.miracl.mdpr-tied-pft-msmarco.ar.dev.txt', command)
                self.assertNotIn('.top', command)

    def test_dry_run_and_failed_retrieval(self):
        with redirect_stdout(StringIO()) as output, patch.object(base.os.path, 'exists', return_value=False), \
                patch.object(base, 'run_command') as retrieve, \
                patch.object(base, 'run_eval_and_return_metric') as evaluate:
            miracl.run_conditions(self.args(condition='bm25-mdpr-tied-pft-msmarco-hybrid.ar', dry_run=True, print_commands=True))
        retrieve.assert_not_called()
        evaluate.assert_not_called()
        self.assertIn('python -m pyserini.fusion', output.getvalue())
        self.assertNotIn('Missing ', output.getvalue())
        with redirect_stdout(StringIO()), patch.object(base.os.path, 'exists', return_value=False), \
                patch.object(base, 'run_command', side_effect=subprocess.CalledProcessError(1, 'search')):
            with self.assertRaises(subprocess.CalledProcessError):
                miracl.run_conditions(self.args())

    def test_cli_and_report(self):
        result = subprocess.run([sys.executable, '-m', 'pyserini.2cr.miracl', '--condition',
                                 'bm25.ar', '--dry-run'], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'report.html'
            miracl.generate_report(self.args(output=str(path)))
            html = path.read_text()
            self.assertIn('run.miracl.bm25.ar.dev.txt', html)
            self.assertNotIn('.top1000.txt', html)
            self.assertNotIn('$topics', html)
