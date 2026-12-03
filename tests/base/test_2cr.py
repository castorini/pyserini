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
import subprocess
import sys
import tempfile
import unittest
from argparse import Namespace
from contextlib import ExitStack, redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import patch

import yaml

base = importlib.import_module('pyserini.2cr._base')
ReproductionStatus = base.ReproductionStatus


def set_scores(node, value):
    if isinstance(node, dict):
        for key, child in node.items():
            if key == 'scores':
                for scores in child:
                    for metric in scores:
                        scores[metric] = value
            else:
                set_scores(child, value)
    elif isinstance(node, list):
        for child in node:
            set_scores(child, value)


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

    def test_normalized_percentage_scores(self):
        for observed, expected, status in [
            (50.0, 50.0, ReproductionStatus.OK),
            (0.0, 1e-7, ReproductionStatus.OK),
            (0.0, 1.1e-7, ReproductionStatus.OKISH),
            (0.0, 0.0199, ReproductionStatus.OKISH),
            (0.0, 0.02, ReproductionStatus.FAIL),
            (0.0, 0.0201, ReproductionStatus.FAIL),
            (50.0, 50.01, ReproductionStatus.OKISH),
            # Keep neighboring inputs distinct after division by 100.
            (50.0, 50.01999999999999, ReproductionStatus.OKISH),
            (50.0, 50.02, ReproductionStatus.FAIL),
            (50.0, 50.02000000000001, ReproductionStatus.FAIL),
            (50.0, 50.03, ReproductionStatus.FAIL),
            (60.0, 50.0, ReproductionStatus.OKISH),
        ]:
            with self.subTest(observed=observed, expected=expected):
                self.assertIs(base.compare_reproduction_score(observed / 100, expected / 100), status)

    def test_nonzero_okish_boundary(self):
        for observed, boundary in [(0.1, 0.1002), (0.5, 0.5002), (0.8, 0.8002)]:
            for expected, status in [
                (math.nextafter(boundary, 0.0), ReproductionStatus.OKISH),
                (boundary, ReproductionStatus.FAIL),
                (math.nextafter(boundary, math.inf), ReproductionStatus.FAIL),
            ]:
                with self.subTest(observed=observed, expected=expected):
                    self.assertIs(base.compare_reproduction_score(observed, expected), status)
                    self.assertIs(base.compare_reproduction_score(expected, observed), ReproductionStatus.OKISH)


class TestRunnerScoreClassification(unittest.TestCase):
    def test_all_runners_classify_and_display_scores(self):
        runners = ['atomic', 'beir', 'bright', 'ciral', 'dse', 'm_beir', 'miracl', 'mmeb', 'mrtydi', 'msmarco', 'odqa']
        args = Namespace(all=True, condition=None, directory='unused', display_commands=False,
                         dry_run=False, skip_eval=False, full_topk=False, collection='msmarco-v1-passage',
                         language=None, dataset=None, model=None)
        for name in runners:
            runner = importlib.import_module(f'pyserini.2cr.{name}')
            filename = {'msmarco': 'msmarco-v1-passage', 'odqa': 'odqa_nq'}.get(name, name)
            config = yaml.safe_load(base.read_file(f'{filename}.yaml'))
            cases = [(0.5, base.ok_str), (0.5001, base.okish_str), (0.5002, base.fail_str), (0.5003, base.fail_str), (0.4, base.okish_str)]
            for expected, label in cases:
                with self.subTest(runner=name, expected=expected):
                    set_scores(config, expected)
                    output = StringIO()
                    with ExitStack() as stack:
                        stack.enter_context(redirect_stdout(output))
                        stack.enter_context(patch.object(runner.yaml, 'safe_load', return_value=config))
                        stack.enter_context(patch.object(runner.os.path, 'exists', return_value=True))
                        command = stack.enter_context(patch.object(runner.os, 'system') if name == 'bright'
                                                      else patch.object(runner, 'run_command'))
                        command.return_value.stdout = 'Top-k Accuracy: 0.5\n'
                        comparison = stack.enter_context(
                            patch.object(runner, 'compare_reproduction_score', wraps=base.compare_reproduction_score)
                        )
                        if name == 'odqa':
                            stack.enter_context(patch.object(
                                runner, 'run_dpr_retrieval_eval_and_return_metric',
                                return_value={f'Top{k}': 50.0 for k in (5, 20, 100, 500, 1000)}
                            ))
                            runner.run_topic_conditions(args, *runner.topic_configs()[1])
                        else:
                            stack.enter_context(patch.object(runner, 'run_eval_and_return_metric', return_value=0.5))
                            runner.run_conditions(args)
                    self.assertGreater(comparison.call_count, 0)
                    self.assertEqual(output.getvalue().count(label), comparison.call_count)
                    for call in comparison.call_args_list:
                        self.assertEqual(len(call.args), 2)
                        self.assertEqual(call.args[0], 0.5)
                        self.assertAlmostEqual(call.args[1], expected)
                        self.assertEqual(call.kwargs, {})
                    if name != 'dse':
                        command.assert_not_called()
                    self.assertIn(f'0.5000 {label}', output.getvalue())
                    if label == base.ok_str:
                        self.assertNotIn(' expected ', output.getvalue())
                    else:
                        self.assertIn(f'{label} expected {expected:.4f}', output.getvalue())


class TestBeirConditionSelection(unittest.TestCase):
    def test_select_feedback_condition_for_one_dataset(self):
        config = yaml.safe_load(base.read_file('beir.yaml'))
        conditions = {c['name']: c for c in config['conditions']}
        for ranker in ('bm25', 'qld'):
            for feedback in ('rocchio', 'rm3'):
                condition = f'{ranker}-{feedback}-flat'
                with self.subTest(condition=condition):
                    output = subprocess.check_output([
                        sys.executable, '-m', 'pyserini.2cr.beir', '--condition', condition,
                        '--dataset', 'scifact', '--dry-run', '--display-commands',
                    ], text=True)
                    self.assertEqual(re.findall(r'^condition (.+):$', output, re.M), [condition])
                    self.assertEqual(re.findall(r'^  - dataset: (.+)$', output, re.M), ['scifact'])
                    self.assertIn(f'--{ranker} --{feedback}', output)
                    scores = next(d['scores'][0] for d in conditions[condition]['datasets'] if d['dataset'] == 'scifact')
                    summary = output.split('Configured scores\n')[1].split('\n\n')[0].splitlines()
                    self.assertEqual(summary[0].split(), [condition])
                    self.assertEqual(summary[1].split(), ['Dataset', 'nDCG@10', 'R@100', 'R@1000'])
                    self.assertEqual([line.split() for line in summary[2:]], [
                        ['scifact', *(f'{scores[metric]:.4f}' for metric in ('nDCG@10', 'R@100', 'R@1000'))]
                    ])

    def test_summary_weights_cqadupstack_once_per_condition(self):
        beir = importlib.import_module('pyserini.2cr.beir')
        names = ['bm25-flat', 'qld-rm3-flat']
        table = {
            'scifact': {('bm25-flat', 'nDCG@10'): 0.3, ('qld-rm3-flat', 'nDCG@10'): 0.6},
            'cqadupstack-android': {('bm25-flat', 'nDCG@10'): 0.5, ('qld-rm3-flat', 'nDCG@10'): 0.0},
            'cqadupstack-english': {('bm25-flat', 'nDCG@10'): 0.9, ('qld-rm3-flat', 'nDCG@10'): 0.4},
        }
        output = StringIO()
        with redirect_stdout(output):
            beir.print_summary(table, names)
        lines = [line.split() for line in output.getvalue().splitlines()]
        self.assertEqual(lines[0], names)
        self.assertIn(['cqa', '0.7000', '-', '-', '0.2000', '-', '-'], lines)
        self.assertIn(['avg', '0.5000', '-', '-', '0.4000', '-', '-'], lines)


class TestFractionalScoreReports(unittest.TestCase):
    def test_odqa_and_dse_reports_use_four_decimal_fractional_scores(self):
        for name, count in [('odqa', 28), ('dse', 6)]:
            with self.subTest(runner=name), tempfile.TemporaryDirectory() as directory:
                runner = importlib.import_module(f'pyserini.2cr.{name}')
                output = Path(directory) / 'report.html'
                runner.generate_report(Namespace(directory='runs', output=str(output)))
                cells = re.findall(r'<td>([0-9.]+)</td>', output.read_text())
                self.assertEqual(len(cells), count)
                for cell in cells:
                    self.assertRegex(cell, r'^[01]\.\d{4}$')
                    self.assertTrue(0 <= float(cell) <= 1)
                if name == 'odqa':
                    config = yaml.safe_load(base.read_file('odqa_tqa.yaml'))
                    expected = config['conditions'][0]['scores'][0]['Top100']
                else:
                    config = yaml.safe_load(base.read_file('dse.yaml'))
                    expected = config['conditions'][0]['datasets'][0]['scores'][0]['Top-1']
                self.assertIn(f'{expected:.4f}', cells)

    def test_reports_and_summaries_preserve_fractional_precision(self):
        for name in ('beir', 'bright', 'miracl', 'mrtydi', 'atomic'):
            with self.subTest(runner=name), tempfile.TemporaryDirectory() as directory:
                runner = importlib.import_module(f'pyserini.2cr.{name}')
                config = yaml.safe_load(base.read_file(f'{name}.yaml'))
                set_scores(config, 0.831)
                report = Path(directory) / 'report.html'
                args = Namespace(directory=directory, output=str(report), all=True, condition=None, dataset=None,
                                 display_commands=False, dry_run=True, skip_eval=True)
                console = StringIO()
                with patch.object(runner.yaml, 'safe_load', return_value=config):
                    runner.generate_report(args)
                    with redirect_stdout(console):
                        runner.run_conditions(args)

                # Unconfigured entries may appear as zeros or dashes in these tables.
                cells = re.findall(r'<td>\s*([0-9.]+)\s*</td>', report.read_text())
                summary = re.findall(r'(?<!\S)([01]\.\d+)(?!\S)', console.getvalue())
                for output, values in [('HTML', cells), ('console', summary)]:
                    with self.subTest(output=output):
                        self.assertIn('0.8310', set(values))
                        self.assertLessEqual(set(values), {'0.8310', '0.0000'})

    def test_miracl_displays_scored_zero_and_missing_languages(self):
        runner = importlib.import_module('pyserini.2cr.miracl')
        config = yaml.safe_load(base.read_file('miracl.yaml'))
        bm25_ar = next(c for c in config['conditions'] if c['name'] == 'bm25.ar')
        dev = next(s for s in bm25_ar['splits'] if s['split'] == 'dev')
        dev['scores'][0]['nDCG@10'] = 0.0
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / 'report.html'
            with patch.object(runner.yaml, 'safe_load', return_value=config):
                runner.generate_report(Namespace(directory=directory, output=str(output)))
            html = output.read_text()
            self.assertRegex(html, r'<td>BM25</td>\s*<td>0\.0000</td>')
            self.assertIn('<td>--</td>', html)

    def test_odqa_skipped_evaluation_prints_fractional_summary(self):
        runner = importlib.import_module('pyserini.2cr.odqa')
        args = Namespace(all=True, condition=None, directory='runs', display_commands=False,
                         dry_run=True, skip_eval=True, full_topk=True)
        output = StringIO()
        with redirect_stdout(output), patch.object(runner, 'run_command') as command:
            runner.run_topic_conditions(args, *runner.topic_configs()[1])
        command.assert_not_called()
        config = yaml.safe_load(base.read_file('odqa_nq.yaml'))
        for score in config['conditions'][0]['scores'][0].values():
            self.assertIn(f'{score:.4f}', output.getvalue())


if __name__ == '__main__':
    unittest.main()
