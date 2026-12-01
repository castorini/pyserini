import importlib
import tempfile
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
            base.run_conditions('ciral', ciral.get_run_command, str,
                                condition=condition['name'])
        self.assertEqual(output.getvalue().count('0.4000'), 4)
        self.assertEqual(output.getvalue().count('0.2000'), 2)
        self.assertIn('  - test-a-pools', output.getvalue())

    def test_reports(self):
        with tempfile.TemporaryDirectory() as directory:
            for split in ('test-a-pools',):
                path = Path(directory) / f'{split}.html'
                ciral.generate_report(self.args(display_split=split, output=str(path)))
                html = path.read_text()
                self.assertIn(f'ciral-v1.0-ha-{split}', html)
                self.assertNotIn('${', html)
                if split == 'test-a-pools':
                    self.assertIn('--topics ciral-v1.0-ha-test-a-native', html)
                    self.assertNotIn('--topics ciral-v1.0-ha-test-a-pools', html)
