import importlib
import os
import re
import subprocess
import sys
import tempfile
import unittest
from argparse import Namespace
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import Mock, patch

import yaml

atomic = importlib.import_module('pyserini.2cr.atomic')
base = importlib.import_module('pyserini.2cr._base')


class TestAtomic(unittest.TestCase):
    def test_image_preparation_runs_only_when_needed(self):
        cases = [
            (['--all'], False, ['prepare', 'run']),
            (['--condition', 'small-i2t'], False, ['prepare', 'run']),
            (['--condition', 'base-i2t'], True, ['run']),
            (['--condition', 'small-t2i'], False, ['run']),
            (['--all', '--cached'], False, ['run']),
            (['--all', '--dry-run'], False, ['run']),
        ]
        for args, ready, expected in cases:
            with self.subTest(args=args, ready=ready), \
                    patch.object(sys, 'argv', ['atomic', '--device', 'cpu', *args]), \
                    patch.object(atomic._atomic_images, 'image_queries_ready', return_value=ready), \
                    patch.object(atomic._atomic_images, 'prepare_validation_images') as prepare, \
                    patch.object(atomic, 'run_conditions') as run, redirect_stdout(StringIO()):
                calls = Mock()
                calls.attach_mock(prepare, 'prepare')
                calls.attach_mock(run, 'run')
                atomic.main()
                self.assertEqual([call[0] for call in calls.mock_calls], expected)

    def test_rescoring_existing_run_skips_image_preparation(self):
        config = yaml.safe_load(base.read_file('atomic.yaml'))
        condition = next(c for c in config['conditions'] if c['name'] == 'small-i2t')
        with tempfile.TemporaryDirectory() as directory:
            runfile, _ = atomic.get_run_command('atomic', condition, condition['topics'][0], directory)
            Path(runfile).touch()
            args = ['atomic', '--condition', 'small-i2t', '--device', 'cpu', '--directory', directory]
            with patch.object(sys, 'argv', args), \
                    patch.object(atomic._atomic_images, 'image_queries_ready', return_value=False) as ready, \
                    patch.object(atomic._atomic_images, 'prepare_validation_images') as prepare, \
                    patch.object(base, 'run_command') as retrieve, \
                    patch.object(base, 'run_eval_command', return_value=0.0) as score, redirect_stdout(StringIO()):
                atomic.main()
            ready.assert_not_called()
            prepare.assert_not_called()
            retrieve.assert_not_called()
            self.assertEqual(score.call_count, 3)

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

    def test_dry_run_uses_the_reference_scores_for_each_query_mode(self):
        config = yaml.safe_load(base.read_file('atomic.yaml'))
        condition = next(c for c in config['conditions'] if c['name'] == 'small-t2i')
        topic = condition['topics'][0]
        for flags, scores_key in (([], 'scores'), (['--cached'], 'cached_scores')):
            with self.subTest(flags=flags), redirect_stdout(StringIO()) as output, \
                    patch.object(sys, 'argv', ['atomic', '--condition', 'small-t2i',
                                               '--device', 'cpu', '--dry-run', *flags]):
                atomic.main()
            for metric, score in topic[scores_key][0].items():
                self.assertIn(f'{metric:7}: {score:.4f}', output.getvalue())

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
