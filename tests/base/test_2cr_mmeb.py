#
# Pyserini: Reproducible IR research with sparse and dense representations
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
# http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
#

import importlib
import re
import subprocess
import sys
import tempfile
import unittest
from argparse import Namespace
from pathlib import Path

import yaml

mmeb = importlib.import_module('pyserini.2cr.mmeb')
base = importlib.import_module('pyserini.2cr._base')


def get_condition(name):
    config = yaml.safe_load(base.read_file('mmeb.yaml'))
    return next(c for c in config['conditions'] if c['name'] == name)


class TestMmeb(unittest.TestCase):
    def test_condition_runs_all_datasets(self):
        result = subprocess.run([
            sys.executable, '-m', 'pyserini.2cr.mmeb',
            '--condition', 'vlm2vec-v2.0', '--dry-run', '--print-commands',
            '--directory', 'runs with spaces',
        ], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        condition = get_condition('vlm2vec-v2.0')
        self.assertEqual(len(condition['topics']), 22)
        for topic in condition['topics']:
            self.assertIn(f'  - {topic["dataset"]}', result.stdout)
            runfile, _ = mmeb.get_run_command('mmeb', condition, topic, 'runs with spaces')
            self.assertIn(f"'{runfile}'", result.stdout)
        self.assertNotIn('Running condition "gme-qwen2-vl-2b-instruct"', result.stdout)

    def test_run_command_uses_dataset_split(self):
        condition = get_condition('gme-qwen2-vl-2b-instruct')
        topic = next(t for t in condition['topics'] if t['dataset'] == 'VisRAG_ChartQA')
        runfile, command = mmeb.get_run_command('mmeb', condition, topic, 'runs')
        self.assertEqual(runfile, 'runs/run.mmeb-visdoc-VisRAG_ChartQA.gme-qwen2-vl-2b-instruct.txt')
        self.assertIn('--index mmeb-visdoc-VisRAG_ChartQA.gme-Qwen2-VL-2B-Instruct', command)
        self.assertIn('--topics mmeb-visdoc-VisRAG_ChartQA-train', command)
        self.assertIn('--threads 16 --batch-size 512', command)

    def test_report_scores_and_eval_commands(self):
        Path('tmp').mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir='tmp') as directory:
            output = Path(directory) / 'mmeb.html'
            mmeb.generate_report(Namespace(directory='', output=str(output)))
            report = output.read_text()
        dataset = 'ViDoRe_arxivqa'
        row = report.split(f'<!-- Condition: {dataset} -->', 1)[1].split('</tr>', 1)[0]
        cells = [cell.strip() for cell in re.findall(r'<td>(.*?)</td>', row)]
        expected = []
        for name in ('vlm2vec-v2.0', 'gme-qwen2-vl-2b-instruct'):
            topic = next(t for t in get_condition(name)['topics'] if t['dataset'] == dataset)
            expected += [f'{topic["scores"][0][metric]:.4f}' for metric in ('nDCG@5', 'nDCG@10', 'R@5', 'R@10')]
        self.assertEqual(cells, expected)
        self.assertIn('mmeb-visdoc-ViDoRe_arxivqa-test \\\n  run.mmeb-visdoc-ViDoRe_arxivqa.vlm2vec-v2.0.txt', report)


if __name__ == '__main__':
    unittest.main()
