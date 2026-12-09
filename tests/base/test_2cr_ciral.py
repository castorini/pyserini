import importlib
import re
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
                patch.object(base, 'run_eval_command', return_value=0.5) as evaluate:
            base.run_conditions('ciral', ciral.get_run_command, condition=condition['name'])
        self.assertEqual({call.args[0].split()[-2] for call in evaluate.call_args_list}, {
            'ciral-v1.0-ha-test-a', 'ciral-v1.0-ha-test-a-pools', 'ciral-v1.0-ha-test-b',
        })

    def test_report_includes_all_splits(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'report.html'
            ciral.generate_report(Namespace(output=str(path), directory=''))
            html = path.read_text()
            self.assertIn('ciral-v1.0-ha-test-a-pools', html)
            self.assertIn('--topics ciral-v1.0-ha-test-a-native', html)
            self.assertNotIn('--topics ciral-v1.0-ha-test-a-pools', html)
            for split_info in ciral.splits:
                self.assertIn(f'>{split_info["label"]}</th>', html)
            for split_info in ciral.splits:
                split = split_info['name']
                self.assertIn(f'run.ciral.bm25-qt.ha.{split}.txt', html)
                self.assertIn(f'ciral-v1.0-ha-{split}', html)
            self.assertEqual(html.count('<table class="table">'), 3)
            panels = re.findall(r'<p class="command-heading">Evaluation commands</p>\s*<pre><code>(.*?)</code></pre>', html, re.S)
            self.assertTrue(panels)
            for panel in panels:
                self.assertEqual(panel.count('python -m pyserini.eval.trec_eval'), 2)
                self.assertIn('-m ndcg_cut.20', panel)
                self.assertIn('-m recall.100', panel)
            ids = re.findall(r'\bid="([^"]+)"', html)
            self.assertEqual(len(ids), len(set(ids)))
