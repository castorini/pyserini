import importlib
import subprocess
import sys
import unittest

import yaml


class TestBeir(unittest.TestCase):
    def test_feedback_dataset_selection(self):
        result = subprocess.run([
            sys.executable, '-m', 'pyserini.2cr.beir', '--condition', 'qld-rm3-flat',
            '--dataset', 'scifact', '--dry-run', '--print-commands',
        ], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('--qld --rm3', result.stdout)
        self.assertIn('  - scifact', result.stdout)
        self.assertNotIn('  - trec-covid', result.stdout)
        self.assertNotIn('Configured scores', result.stdout)

    def test_bge_topic_keys_and_prefix_exceptions(self):
        beir = importlib.import_module('pyserini.2cr.beir')
        config = yaml.safe_load(beir.read_file('beir.yaml'))
        conditions = {c['name']: c for c in config['conditions']}
        condition = conditions['bge-base-en-v1.5.faiss']
        topics = {t['dataset']: t for t in condition['topics']}
        for dataset in ('scifact', 'quora', 'arguana'):
            _, command = beir.get_run_command('beir', condition, topics[dataset])
            self.assertEqual('Represent this sentence' in command, dataset == 'scifact')
        topic = conditions['bge-base-en-v1.5.lucene-flat']['topics'][0]
        dataset = topic['dataset']
        self.assertEqual(topic['topic_key'], f'beir-v1.0.0-{dataset}')
        self.assertEqual(topic['eval_key'], f'beir-v1.0.0-{dataset}-test')
