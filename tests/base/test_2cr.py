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
import math
import re
import shlex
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
ReproductionStatus = base.ReproductionStatus


class TestScoreClassification(unittest.TestCase):
    def test_equality_and_floating_point_differences(self):
        for observed, expected in [(0.0, 0.0), (1.0, 1.0), (0.3, 0.1 + 0.2), (0.5 + 5e-10, 0.5), (0.5 - 5e-10, 0.5)]:
            with self.subTest(observed=observed, expected=expected):
                self.assertIs(base.compare_reproduction_score(observed, expected), ReproductionStatus.OK)

    def test_inclusive_numerical_boundary(self):
        # Subtraction from zero isolates the exact boundary from cancellation.
        for delta, status in [
            (math.nextafter(1e-9, 0.0), ReproductionStatus.OK),
            (1e-9, ReproductionStatus.OK),
            (math.nextafter(1e-9, math.inf), ReproductionStatus.OKISH),
        ]:
            with self.subTest(delta=delta):
                self.assertIs(base.compare_reproduction_score(0.0, delta), status)
                self.assertIs(base.compare_reproduction_score(delta, 0.0), status)

    def test_improvements_and_regressions(self):
        for observed, expected, status in [
            (0.5001, 0.5, ReproductionStatus.OKISH),
            (0.9, 0.5, ReproductionStatus.OKISH),
            (0.4999, 0.5, ReproductionStatus.OKISH),
            (0.4997, 0.5, ReproductionStatus.FAIL),
            (0.1, 0.5, ReproductionStatus.FAIL),
        ]:
            with self.subTest(observed=observed, expected=expected):
                self.assertIs(base.compare_reproduction_score(observed, expected), status)

    def test_strict_okish_boundary(self):
        for delta, status in [
            (math.nextafter(0.0002, 0.0), ReproductionStatus.OKISH),
            (0.0002, ReproductionStatus.FAIL),
            (math.nextafter(0.0002, math.inf), ReproductionStatus.FAIL),
        ]:
            with self.subTest(delta=delta):
                self.assertIs(base.compare_reproduction_score(0.0, delta), status)
                # Improvements remain OKish even at or above the threshold.
                self.assertIs(base.compare_reproduction_score(delta, 0.0), ReproductionStatus.OKISH)

    def test_nonzero_okish_boundary(self):
        observed, boundary = 0.5, 0.5002
        for expected, status in [
            (math.nextafter(boundary, 0.0), ReproductionStatus.OKISH),
            (boundary, ReproductionStatus.FAIL),
            (math.nextafter(boundary, math.inf), ReproductionStatus.FAIL),
        ]:
            with self.subTest(observed=observed, expected=expected):
                self.assertIs(base.compare_reproduction_score(observed, expected), status)
                self.assertIs(base.compare_reproduction_score(expected, observed), ReproductionStatus.OKISH)


class TestOdqaScoreClassification(unittest.TestCase):
    def test_runner_score_labels(self):
        runner = importlib.import_module('pyserini.2cr.odqa')
        args = Namespace(all=True, condition=None, directory='unused', print_commands=False,
                         dry_run=False)
        config = yaml.safe_load(base.read_file('odqa.yaml'))
        config['conditions'] = config['conditions'][:1]
        for topic in config['conditions'][0]['topics']:
            topic['scores'] = [{metric: 0.5002 for metric in topic['scores'][0]}]
        output = StringIO()
        with (
            redirect_stdout(output),
            patch.object(base, 'read_file', return_value=yaml.safe_dump(config)),
            patch.object(base, 'run_eval_command', return_value=0.5),
            patch.object(runner.os.path, 'exists', return_value=True),
            patch.object(base, 'run_command') as command,
        ):
            runner.run_conditions('odqa', runner.get_run_command, condition=None if args.all else args.condition,
                                  directory=args.directory, dry_run=args.dry_run,
                                  print_commands=args.print_commands)

        command.assert_not_called()
        self.assertIn(f'0.5000 {base.fail_str} expected 0.5002', output.getvalue())


class TestMbeir(unittest.TestCase):
    def test_condition_uses_the_union_and_local_indexes(self):
        model = 'clip-sf-large'
        result = subprocess.run([
            sys.executable, '-m', 'pyserini.2cr.mbeir',
            '--condition', model, '--dry-run', '--print-commands',
        ], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)

        lines = result.stdout.replace('\\\n', '').splitlines()
        commands = [line for line in lines if line.startswith('python -m pyserini.search.faiss ')]
        self.assertEqual(len(commands), 32)
        cirr_indexes_by_run = {}
        for command in commands:
            args = shlex.split(command)
            if args[args.index('--topics') + 1] == 'm-beir-cirr_task7-test':
                cirr_indexes_by_run[args[args.index('--output') + 1]] = args[args.index('--index') + 1]

        self.assertEqual(cirr_indexes_by_run, {
            f'run.m-beir-cirr_task7.union.{model}.txt': f'm-beir-union.{model}',
            f'run.m-beir-cirr_task7.local.{model}.txt': f'm-beir-cirr_task7.{model}',
        })
        self.assertNotIn('blip-ff-large', result.stdout)


class TestFractionalScoreReports(unittest.TestCase):
    def test_odqa_and_dse_reports_use_four_decimal_fractional_scores(self):
        for name in ('odqa', 'dse'):
            with self.subTest(runner=name), tempfile.TemporaryDirectory() as directory:
                runner = importlib.import_module(f'pyserini.2cr.{name}')
                output = Path(directory) / 'report.html'
                runner.generate_report(Namespace(directory='runs', output=str(output)))
                cells = re.findall(r'<td>([0-9.]+)</td>', output.read_text())
                self.assertTrue(cells, "Report should contain score cells")
                for cell in cells:
                    self.assertRegex(cell, r'^[01]\.\d{4}$')
                    self.assertTrue(0 <= float(cell) <= 1)
                if name == 'odqa':
                    config = yaml.safe_load(base.read_file('odqa.yaml'))
                    expected = config['conditions'][0]['topics'][0]['scores'][0]['Top100']
                else:
                    config = yaml.safe_load(base.read_file('dse.yaml'))
                    expected = config['conditions'][0]['topics'][0]['scores'][0]['Top-1']
                self.assertIn(f'{expected:.4f}', cells)

    def test_odqa_dry_run_prints_fractional_scores(self):
        runner = importlib.import_module('pyserini.2cr.odqa')
        args = Namespace(all=True, condition=None, directory='runs', print_commands=False,
                         dry_run=True)
        output = StringIO()
        with redirect_stdout(output), patch.object(base, 'run_command') as command:
            runner.run_conditions('odqa', runner.get_run_command, condition=None if args.all else args.condition,
                                  directory=args.directory, dry_run=args.dry_run,
                                  print_commands=args.print_commands)
        command.assert_not_called()
        self.assertNotIn('Metric =', output.getvalue())
        config = yaml.safe_load(base.read_file('odqa.yaml'))
        for score in config['conditions'][0]['topics'][1]['scores'][0].values():
            self.assertIn(f'{score:.4f}', output.getvalue())


if __name__ == '__main__':
    unittest.main()
