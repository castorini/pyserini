import importlib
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
    def test_vit_l_text_runs(self):
        model = 'ViT-L-14.laion2b_s32b_b82k'
        for condition in yaml.safe_load(base.read_file('atomic.yaml'))['conditions']:
            if not condition['name'].endswith('-t2i'):
                continue
            topic = next(t for t in condition['topics'] if t['model'] == model)
            live, cmd = atomic.get_run_command('atomic', condition, topic)
            cached, original = atomic.get_run_command('atomic', condition, topic, cached=True)
            self.assertNotEqual(live, cached)
            self.assertIn(f'--encoder-class atomic --encoder {model}', cmd)
            self.assertNotIn('--encoded-queries', cmd)
            self.assertIn(f'--encoded-queries atomic-v0.2.1-text-{model}-validation', original)
            self.assertEqual(cmd.split('--index ')[1].split()[0], original.split('--index ')[1].split()[0])

    def test_condition_runs_all_configured_models(self):
        result = subprocess.run([
            sys.executable, '-m', 'pyserini.2cr.atomic',
            '--condition', 'large-i2t', '--dry-run', '--print-commands',
            '--directory', 'runs with spaces',
        ], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        config = yaml.safe_load(base.read_file('atomic.yaml'))
        condition = next(c for c in config['conditions'] if c['name'] == 'large-i2t')
        for topic in condition['topics']:
            self.assertIn(f'  - {topic["model"]}', result.stdout)
            runfile, _ = atomic.get_run_command('atomic', condition, topic, 'runs with spaces')
            self.assertIn(f"'{runfile}'", result.stdout)
        self.assertNotIn('Running condition "large-t2i"', result.stdout)

    def test_report_runfile_and_small_i2t_scores(self):
        Path('tmp').mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir='tmp') as directory:
            output = Path(directory) / 'atomic.html'
            atomic.generate_report(Namespace(directory='', output=str(output)))
            report = output.read_text()
        model = 'ViT-L-14.laion2b_s32b_b82k'
        self.assertIn('run.atomic.ViT-L-14.laion2b_s32b_b82k.small-i2t.txt', report)
        row = report.split(f'<!-- Condition: {model} -->', 1)[1].split('</tr>', 1)[0]
        cells = re.findall(r'<td>(.*?)</td>', row)
        config = yaml.safe_load(base.read_file('atomic.yaml'))
        condition = next(c for c in config['conditions'] if c['name'] == 'small-i2t')
        topic = next(t for t in condition['topics'] if t['model'] == model)
        scores = topic['scores'][0]
        self.assertEqual([cell.strip() for cell in cells[-3:]],
                         [f'{scores[metric]:.4f}' for metric in ('MRR@10', 'R@10', 'R@1000')])
