import importlib
import os
import re
import subprocess
import sys
import tempfile
import unittest
from argparse import Namespace
from pathlib import Path

import yaml

atomic = importlib.import_module('pyserini.2cr.atomic')
base = importlib.import_module('pyserini.2cr._base')


class TestAtomic(unittest.TestCase):
    def test_live_and_cached_commands(self):
        for condition in yaml.safe_load(base.read_file('atomic.yaml'))['conditions']:
            size, direction = condition['name'].split('-')
            corpus = 'validation' if size == 'small' else size
            for topic in condition['topics']:
                model = topic['model']
                with self.subTest(condition=condition['name'], model=model):
                    live, cmd = atomic.get_run_command('atomic', condition, topic)
                    cached, original = atomic.get_run_command('atomic', condition, topic, cached=True)
                    self.assertNotEqual(live, cached)
                    self.assertIn(f'--encoder-class atomic --encoder {model}', cmd)
                    self.assertNotIn('--encoded-queries', cmd)
                    if direction == 't2i':
                        index = f'atomic-v0.2.{model}.image.{corpus}'
                        self.assertIn(f'--topics atomic.validation.text.{model}', cmd)
                        self.assertNotIn('--multimodal', cmd)
                        source = 'v0.2.1-text'
                    else:
                        index = f'atomic-v0.2.1.{model}.text.{corpus}'
                        self.assertIn('--topics collections/atomic-images/topics.json', cmd)
                        self.assertIn('--multimodal', cmd)
                        self.assertIn(f'--topics atomic.validation.image.{model}', original)
                        source = 'v0.2-image'
                    for command in (cmd, original):
                        self.assertIn(f'--index {index}', command)
                    self.assertIn(f'--encoded-queries atomic-{source}-{model}-validation', original)

    def test_condition_runs_all_configured_models(self):
        result = subprocess.run([
            sys.executable, '-m', 'pyserini.2cr.atomic',
            '--condition', 'large-i2t', '--dry-run', '--print-commands',
            '--directory', 'runs with spaces',
        ], capture_output=True, text=True, env=dict(os.environ, CUDA_VISIBLE_DEVICES='', HIP_VISIBLE_DEVICES=''))
        self.assertEqual(result.returncode, 0, result.stderr)
        config = yaml.safe_load(base.read_file('atomic.yaml'))
        condition = next(c for c in config['conditions'] if c['name'] == 'large-i2t')
        for topic in condition['topics']:
            self.assertIn(f'  - {topic["model"]}', result.stdout)
            runfile, _ = atomic.get_run_command('atomic', condition, topic, 'runs with spaces')
            self.assertIn(f"'{runfile}'", result.stdout)
        self.assertNotIn('Running condition "large-t2i"', result.stdout)
        self.assertNotIn('--device cuda:', result.stdout)

    def test_cuda_command_uses_separate_runfile(self):
        result = subprocess.run([
            sys.executable, '-m', 'pyserini.2cr.atomic',
            '--condition', 'small-t2i', '--device', 'cuda:0', '--dry-run', '--print-commands',
        ], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('--device cuda:0', result.stdout)
        self.assertIn('run.atomic.live.cuda0.ViT-L-14.laion2b_s32b_b82k.small-t2i.txt', result.stdout)
        self.assertNotIn('--faiss-device', result.stdout)

    def test_report_runfile_and_small_i2t_scores(self):
        Path('tmp').mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir='tmp') as directory:
            output = Path(directory) / 'atomic.html'
            atomic.generate_report(Namespace(directory='', output=str(output)))
            report = output.read_text()
        model = 'ViT-L-14.laion2b_s32b_b82k'
        self.assertIn('run.atomic.live.ViT-L-14.laion2b_s32b_b82k.small-i2t.txt', report)
        row = report.split(f'<!-- Condition: {model} -->', 1)[1].split('</tr>', 1)[0]
        cells = re.findall(r'<td>(.*?)</td>', row)
        config = yaml.safe_load(base.read_file('atomic.yaml'))
        condition = next(c for c in config['conditions'] if c['name'] == 'small-i2t')
        topic = next(t for t in condition['topics'] if t['model'] == model)
        scores = topic['scores'][0]
        self.assertEqual([cell.strip() for cell in cells[-3:]],
                         [f'{scores[metric]:.4f}' for metric in ('MRR@10', 'R@10', 'R@1000')])
