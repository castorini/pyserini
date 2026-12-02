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
    def test_pooled_topics_use_distinct_qrels(self):
        config = yaml.safe_load(base.read_file('ciral.yaml'))
        condition = next(c for c in config['conditions'] if c['name'] == 'bm25-qt.ha')
        topics = {topic['split']: topic for topic in condition['topics']}
        self.assertEqual(topics['test-a']['topic_key'], topics['test-a-pools']['topic_key'])
        with redirect_stdout(StringIO()), patch.object(base.os.path, 'exists', return_value=True), \
                patch.object(base, 'run_eval_and_return_metric', return_value=0.5) as evaluate:
            base.run_conditions('ciral', ciral.get_run_command, str, condition=condition['name'])
        self.assertEqual([call.args[1] for call in evaluate.call_args_list], [
            f'ciral-v1.0-ha-{split}'
            for split in ('test-a', 'test-a-pools', 'test-b') for _ in range(2)
        ])

    def test_pooled_report_uses_test_a_topics(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'report.html'
            ciral.generate_report(Namespace(display_split='test-a-pools', output=str(path), directory=''))
            html = path.read_text()
            self.assertIn('ciral-v1.0-ha-test-a-pools', html)
            self.assertIn('--topics ciral-v1.0-ha-test-a-native', html)
            self.assertNotIn('--topics ciral-v1.0-ha-test-a-pools', html)
