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
        values = dict(all=False, condition='bm25-qt', language='hausa', directory='',
                      dry_run=False, skip_eval=False, display_commands=False)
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
        with redirect_stdout(StringIO()), patch.object(base.os.path, 'exists', return_value=True), \
                patch.object(base, 'run_eval_and_return_metric', side_effect=evaluate):
            results = base.run_conditions(self.args(collection='ciral', all=True), ciral.get_run_command,
                                          str, select_condition=lambda c: c['name'] == condition['name'])
        self.assertEqual(results[condition['name']][topics[0]['eval_key']]['nDCG@20'], 0.4)
        self.assertEqual(results[condition['name']][topics[1]['eval_key']]['nDCG@20'], 0.2)

    def test_language_filtering(self):
        with redirect_stdout(StringIO()) as output, patch.object(base.os.path, 'exists', return_value=True), \
                patch.object(base, 'run_command') as retrieve, \
                patch.object(base, 'run_eval_and_return_metric', return_value=0.1234) as evaluate:
            ciral.run_conditions(self.args())
        retrieve.assert_not_called()
        self.assertEqual(evaluate.call_count, 6)
        self.assertTrue(all(call.args[1].startswith('ciral-v1.0-ha-') for call in evaluate.call_args_list))
        self.assertIn('0.1234', output.getvalue())

    def test_fusion_missing_inputs_and_dry_run(self):
        for dry_run in (False, True):
            with self.subTest(dry_run=dry_run), redirect_stdout(StringIO()) as output, \
                    patch.object(base.os.path, 'exists', return_value=False), \
                    patch.object(base, 'run_command') as retrieve, \
                    patch.object(base, 'run_eval_and_return_metric') as evaluate:
                ciral.run_conditions(self.args(condition='bm25-dt-afriberta-dpr-fusion', dry_run=dry_run))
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
