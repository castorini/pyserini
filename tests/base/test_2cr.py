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
from html import unescape
from io import StringIO
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import yaml

base = importlib.import_module('pyserini.2cr._base')
atomic = importlib.import_module('pyserini.2cr.atomic')
beir = importlib.import_module('pyserini.2cr.beir')
ciral = importlib.import_module('pyserini.2cr.ciral')
dse = importlib.import_module('pyserini.2cr.dse')
miracl = importlib.import_module('pyserini.2cr.miracl')
mrtydi = importlib.import_module('pyserini.2cr.mrtydi')
msmarco = importlib.import_module('pyserini.2cr.msmarco')
odqa = importlib.import_module('pyserini.2cr.odqa')
ReproductionStatus = base.ReproductionStatus


def load_conditions(collection):
    conditions = yaml.safe_load(base.read_file(f'{collection}.yaml'))['conditions']
    return {condition['name']: condition for condition in conditions}


def run_2cr(collection, *args):
    cmd = [sys.executable, '-m', f'pyserini.2cr.{collection}', *args]
    return subprocess.run(cmd, stdout=subprocess.PIPE, text=True, check=True).stdout


def dry_run(collection, condition, *args):
    output = run_2cr(collection, '--condition', condition, '--dry-run', '--print-commands', *args)
    return output.replace('\\\n', '')


def search_commands(output):
    # Quoted query prefixes can span multiple lines.
    return [shlex.split(cmd) for cmd in output.split('python -m ') if cmd.startswith('pyserini.search.')]


def generate_report(runner, directory=''):
    with tempfile.TemporaryDirectory() as tmp:
        output = Path(tmp) / 'report.html'
        runner.generate_report(Namespace(directory=directory, output=str(output)))
        return unescape(output.read_text())


def get_arg(args, name):
    try:
        value = args[args.index(name) + 1]
    except (ValueError, IndexError):
        raise AssertionError(f'Missing argument or value for {name}: {args}') from None
    if value.startswith('--'):
        raise AssertionError(f'Expected a value for {name}, found {value}: {args}')
    return value


def find_command(commands, name, value):
    for cmd in commands:
        if name in cmd and get_arg(cmd, name) == value:
            return cmd
    raise AssertionError(f'No command found with {name} {value}')


class TestScoreClassification(unittest.TestCase):
    def test_score_thresholds(self):
        for observed, expected, status in [
            (0.3, 0.1 + 0.2, ReproductionStatus.OK),
            (0.0, 1e-9, ReproductionStatus.OK),
            (math.nextafter(1e-9, math.inf), 0.0, ReproductionStatus.OKISH),
            (0.5, math.nextafter(0.5002, 0.0), ReproductionStatus.OKISH),
            (0.5, 0.5002, ReproductionStatus.FAIL),
            (0.1, 0.5, ReproductionStatus.FAIL),
            (0.9, 0.5, ReproductionStatus.OKISH),
        ]:
            with self.subTest(observed=observed, expected=expected):
                self.assertIs(base.compare_reproduction_score(observed, expected), status)


class TestCommandFormatting(unittest.TestCase):
    def test_hybrid_run_keeps_topics_on_same_line(self):
        command = ('python -m pyserini.search.hybrid dense --index wikipedia.dpr '
                   'sparse --index wikipedia fusion --alpha 1.2 '
                   'run --topics nq-test --output run.txt')
        formatted = base.format_run_command(command)
        self.assertRegex(formatted, r'run[ \t]+--topics nq-test')
        self.assertEqual(shlex.split(formatted.replace('\\\n', '')), shlex.split(command))


class TestSharedRunner(unittest.TestCase):
    config = """
    conditions:
      - name: selected
        display: selected
        topics:
          - display: test
            topic_key: test-topics
            eval_key: test-qrels
            metric_definitions: {nDCG@10: -c -m ndcg_cut.10}
            scores: [{nDCG@10: 0.5}]
      - name: other
        display: other
        topics: []
    """

    def test_execution_flags_and_command_printing(self):
        def check(name, *, retrievals, evaluations, existing=False, is_dry_run=False, print_commands=False):
            with self.subTest(scenario=name), tempfile.TemporaryDirectory() as directory:
                runfile = Path(directory) / 'run.txt'
                if existing:
                    runfile.touch()

                command = Mock(return_value=(str(runfile), f'python retrieve --output {runfile}'))

                with (redirect_stdout(StringIO()) as output,
                      patch.object(base, 'read_file', return_value=self.config),
                      patch.object(base, 'run_command', side_effect=lambda *args, **kwargs: runfile.touch()) as retrieve,
                      patch.object(base, 'run_eval_command', return_value=0.5) as evaluate):
                    base.run_conditions('test', command, condition='selected', dry_run=is_dry_run, print_commands=print_commands)
                self.assertEqual(retrieve.call_count, retrievals)
                self.assertEqual(evaluate.call_count, evaluations)
                stdout = output.getvalue()
                self.assertEqual('```bash' in stdout, print_commands)
                self.assertNotIn('Running condition "other"', stdout)
                self.assertIn('0.5000' if is_dry_run else '0.5000 [OK]', stdout)
                self.assertNotIn(' expected ', stdout)

        check('retrieve_and_evaluate', retrievals=1, evaluations=1)
        check('reuse_and_print', existing=True, print_commands=True, retrievals=0, evaluations=1)
        check('dry_run_missing', is_dry_run=True, retrievals=0, evaluations=0)
        check('dry_run_existing_and_print', existing=True, is_dry_run=True, print_commands=True, retrievals=0, evaluations=0)

    def test_failure_shows_expected_score(self):
        with (redirect_stdout(StringIO()) as output,
              patch.object(base, 'read_file', return_value=self.config),
              patch.object(base.os.path, 'exists', return_value=True),
              patch.object(base, 'run_eval_command', return_value=0.4)):
            base.run_conditions('test', lambda *args: ('run.txt', 'retrieve'), condition='selected')
        self.assertIn(f'0.4000 {base.fail_str} expected 0.5000', output.getvalue())

    def test_custom_eval_command(self):
        def eval_command(topic, metric, runfile):
            return f'python evaluate --metric {metric} {runfile}'

        with (redirect_stdout(StringIO()) as output,
              patch.object(base, 'read_file', return_value=self.config),
              patch.object(base.os.path, 'exists', return_value=True),
              patch.object(base, 'run_eval_command', return_value=0.5) as evaluate):
            base.run_conditions('test', lambda *args: ('run.txt', 'retrieve'), condition='selected', print_commands=True, get_eval_command=eval_command)
        expected = 'python evaluate --metric nDCG@10 run.txt'
        evaluate.assert_called_once_with(expected)
        self.assertIn(expected, output.getvalue())


class TestEvaluatorSelection(unittest.TestCase):
    def test_default_is_trec_eval(self):
        topic = {'eval_key': 'test-qrels', 'metric_definitions': {'nDCG@10': '-c -m ndcg_cut.10'}}
        command = base.get_eval_command(topic, 'nDCG@10', 'run with spaces.txt')
        self.assertEqual(command, "python -m pyserini.eval.trec_eval -c -m ndcg_cut.10 test-qrels 'run with spaces.txt'")
        with patch.object(base, 'run_command', return_value=SimpleNamespace(stdout='ndcg_cut_10\tall\t0.5000\n')):
            self.assertEqual(base.run_eval_command(command), 0.5)

    def test_dpr_selection_and_fractional_score(self):
        topic = {'evaluator': 'pyserini.eval.evaluate_dpr_retrieval', 'metric_definitions': {'Top20': '--topk 20'}}
        command = base.get_eval_command(topic, 'Top20', 'run with spaces.json')
        self.assertEqual(command, "python -m pyserini.eval.evaluate_dpr_retrieval --retrieval 'run with spaces.json' --topk 20")
        with patch.object(base, 'run_command', return_value=SimpleNamespace(stdout='Top20\taccuracy: 0.6399\n')):
            self.assertEqual(base.run_eval_command(command), 0.6399)

    def test_unknown_evaluator_is_rejected(self):
        with self.assertRaisesRegex(ValueError, 'Unknown evaluator'):
            base.get_eval_command({'evaluator': 'unknown'}, 'Top20', 'run.json')


class TestFractionalScoreReports(unittest.TestCase):
    def test_odqa_and_dse_reports_use_four_decimal_fractional_scores(self):
        for runner, score in [(odqa, '0.8315'), (dse, '0.4302')]:
            with self.subTest(runner=runner.__name__):
                self.assertRegex(generate_report(runner, 'runs'), rf'<td>\s*{re.escape(score)}\s*</td>')


class TestAtomic(unittest.TestCase):
    def test_needs_image_queries(self):
        with tempfile.TemporaryDirectory() as directory:
            self.assertFalse(atomic.needs_image_queries(atomic.get_run_command, 'small-t2i', directory))
            self.assertTrue(atomic.needs_image_queries(atomic.get_run_command, 'small-i2t', directory))
            Path(directory, 'run.atomic.live.ViT-L-14.laion2b_s32b_b82k.small-i2t.txt').touch()
            self.assertFalse(atomic.needs_image_queries(atomic.get_run_command, 'small-i2t', directory))

    def test_image_preparation_runs_only_when_needed(self):
        def check(*, ready, is_dry_run, preparations):
            args = ['atomic', '--all', '--device', 'cpu']
            if is_dry_run:
                args.append('--dry-run')
            with (self.subTest(ready=ready, dry_run=is_dry_run),
                  patch.object(sys, 'argv', args),
                  patch.object(atomic, 'needs_image_queries', return_value=True),
                  patch.object(atomic._atomic_images, 'image_queries_ready', return_value=ready),
                  patch.object(atomic._atomic_images, 'prepare_validation_images') as prepare,
                  patch.object(atomic, 'run_conditions'),
                  redirect_stdout(StringIO())):
                atomic.main()
                self.assertEqual(prepare.call_count, preparations)

        check(ready=False, is_dry_run=False, preparations=1)
        check(ready=True, is_dry_run=False, preparations=0)
        check(ready=False, is_dry_run=True, preparations=0)

    def test_large_i2t_cpu_commands(self):
        output = dry_run('atomic', 'large-i2t', '--device', 'cpu', '--directory', 'runs with spaces')
        model = 'ViT-L-14.laion2b_s32b_b82k'
        args = find_command(search_commands(output), '--encoder', model)
        self.assertEqual(get_arg(args, '--output'), f'runs with spaces/run.atomic.live.{model}.large-i2t.txt')
        self.assertEqual(get_arg(args, '--topics'), 'collections/atomic-images/topics.json')
        self.assertIn('--multimodal', args)
        self.assertEqual(get_arg(args, '--index'), f'atomic-v0.2.1.{model}.text.large')
        self.assertNotIn('--device cuda:', output)

    def test_cuda_command_uses_separate_runfile(self):
        output = dry_run('atomic', 'small-t2i', '--device', 'cuda:0')
        model = 'ViT-L-14.laion2b_s32b_b82k'
        args = find_command(search_commands(output), '--encoder', model)
        self.assertEqual(get_arg(args, '--device'), 'cuda:0')
        self.assertEqual(get_arg(args, '--output'), f'run.atomic.live.cuda0.{model}.small-t2i.txt')
        self.assertNotIn('--faiss-device', output)

    def test_report_runfile_and_small_i2t_score(self):
        html = generate_report(atomic)
        self.assertIn('run.atomic.live.ViT-L-14.laion2b_s32b_b82k.small-i2t.txt', html)
        self.assertRegex(html, r'<td>\s*0\.3158\s*</td>')


class TestBeir(unittest.TestCase):
    def test_feedback_across_datasets(self):
        commands = search_commands(dry_run('beir', 'qld-rm3-flat'))
        for dataset in ('scifact', 'trec-covid'):
            with self.subTest(dataset=dataset):
                args = find_command(commands, '--topics', f'beir-v1.0.0-{dataset}.test')
                self.assertIn('--qld', args)
                self.assertIn('--rm3', args)

    def test_bge_prefix_exceptions(self):
        conditions = load_conditions('beir')
        condition = conditions['bge-base-en-v1.5.faiss']
        topics = {topic['dataset']: topic for topic in condition['topics']}
        for dataset in ('scifact', 'quora', 'arguana'):
            with self.subTest(dataset=dataset):
                _, command = beir.get_run_command('beir', condition, topics[dataset])
                self.assertEqual('Represent this sentence' in command, dataset == 'scifact')

    def test_topic_and_eval_keys(self):
        for name, condition in load_conditions('beir').items():
            for topic in condition['topics']:
                dataset = topic['dataset']
                with self.subTest(condition=name, dataset=dataset):
                    expected = f'beir-v1.0.0-{dataset}.test'
                    self.assertEqual(topic['topic_key'], expected)
                    self.assertEqual(topic['eval_key'], expected)


class TestBright(unittest.TestCase):
    def test_query_prefix_across_datasets(self):
        output = dry_run('bright', 'reason-embed-qwen3-4b-0928')
        commands = search_commands(output)
        for dataset, prefix in [('biology', 'Given a Biology post'), ('earth-science', 'Given an Earth Science post')]:
            with self.subTest(dataset=dataset):
                args = find_command(commands, '--topics', f'bright-{dataset}-original')
                self.assertIn(prefix, get_arg(args, '--query-prefix'))
        self.assertIn('bright-biology run.bright.reason-embed-qwen3-4b-0928.biology.txt', output)


class TestCiral(unittest.TestCase):
    def test_pooled_topics_use_distinct_qrels(self):
        condition = load_conditions('ciral')['bm25-qt.ha']
        topics = {topic['split']: topic for topic in condition['topics']}
        self.assertEqual(topics['test-a']['topic_key'], topics['test-a-pools']['topic_key'])
        with (redirect_stdout(StringIO()),
              patch.object(base.os.path, 'exists', return_value=True),
              patch.object(base, 'run_eval_command', return_value=0.5) as evaluate):
            base.run_conditions('ciral', ciral.get_run_command, condition=condition['name'])
        self.assertEqual({shlex.split(call.args[0])[-2] for call in evaluate.call_args_list}, {
            'ciral-v1.0-ha-test-a', 'ciral-v1.0-ha-test-a-pools', 'ciral-v1.0-ha-test-b',
        })

    def test_report_uses_native_topics_for_pooled_qrels(self):
        html = generate_report(ciral)
        self.assertIn('ciral-v1.0-ha-test-a-pools', html)
        self.assertIn('--topics ciral-v1.0-ha-test-a-native', html)
        self.assertNotIn('--topics ciral-v1.0-ha-test-a-pools', html)


class TestDse(unittest.TestCase):
    def test_wiki_ss_and_trec_eval(self):
        output = dry_run('dse', 'dse')
        args = find_command(search_commands(output), '--topics', 'wiki-ss-nq')
        self.assertEqual(get_arg(args, '--index'), 'wiki-ss.dse')
        self.assertIn('python -m pyserini.eval.evaluate_wiki_ss_run --run-file run.dse.dse.wiki-ss-nq.txt --k 20', output)
        self.assertIn('python -m pyserini.eval.trec_eval -c -m ndcg_cut.10 slidevqa run.dse.dse.slidevqa.txt', output)


class TestMbeir(unittest.TestCase):
    def test_condition_uses_the_union_and_local_indexes(self):
        model = 'clip-sf-large'
        output = dry_run('mbeir', model)

        cirr_indexes_by_run = {
            get_arg(args, '--output'): get_arg(args, '--index')
            for args in search_commands(output)
            if args[0] == 'pyserini.search.faiss' and get_arg(args, '--topics') == 'm-beir-cirr_task7-test'
        }
        self.assertEqual(cirr_indexes_by_run, {
            f'run.mbeir-cirr-task7.union.{model}.txt': f'm-beir-union.{model}',
            f'run.mbeir-cirr-task7.local.{model}.txt': f'm-beir-cirr_task7.{model}',
        })
        self.assertNotIn('blip-ff-large', output)


class TestMiracl(unittest.TestCase):
    def test_fusion_failure_propagates(self):
        with (redirect_stdout(StringIO()),
              patch.object(base.os.path, 'exists', return_value=False),
              patch.object(base, 'run_command', side_effect=subprocess.CalledProcessError(1, 'fusion')) as retrieve,
              patch.object(base, 'run_eval_command') as evaluate,
              self.assertRaises(subprocess.CalledProcessError)):
            base.run_conditions('miracl', miracl.get_run_command, condition='bm25-mdpr-tied-pft-msmarco-hybrid.ar')
        retrieve.assert_called_once()
        args, kwargs = retrieve.call_args_list[0]
        self.assertTrue(kwargs['check'])
        command = args[0]
        self.assertIn('run.miracl.bm25.ar.train.txt', command)
        self.assertIn('run.miracl.mdpr-tied-pft-msmarco.ar.train.txt', command)
        self.assertNotIn('.top', command)
        evaluate.assert_not_called()


class TestMmeb(unittest.TestCase):
    def test_visdoc_topic_selection(self):
        output = dry_run('mmeb', 'vlm2vec-v2.0')
        commands = search_commands(output)
        for dataset, split in [('ViDoRe_arxivqa', 'test'), ('VisRAG_ChartQA', 'train')]:
            with self.subTest(dataset=dataset):
                args = find_command(commands, '--topics', f'mmeb-visdoc-{dataset}-{split}')
                self.assertEqual(get_arg(args, '--output'), f'run.mmeb-visdoc-{dataset}.vlm2vec-v2.0.txt')
        self.assertIn('mmeb-visdoc-ViDoRe_arxivqa-test run.mmeb-visdoc-ViDoRe_arxivqa.vlm2vec-v2.0.txt', output)
        self.assertNotIn('gme-qwen2-vl-2b-instruct', output)


class TestMrtydi(unittest.TestCase):
    def test_report_quotes_run_directory(self):
        html = generate_report(mrtydi, 'runs with spaces')
        self.assertIn('mrtydi-v1.1-arabic-test', html)
        self.assertIn("'runs with spaces/run.mrtydi.bm25.ar.test.txt'", html)
        self.assertNotIn('$topics', html)


class TestMsmarco(unittest.TestCase):
    def test_v2_passage_topic_coverage(self):
        expected = ('msmarco-v2-passage-dev', 'msmarco-v2-passage-dev2', 'dl21', 'dl22', 'dl23')
        for name, condition in load_conditions('msmarco-v2-passage').items():
            with self.subTest(condition=name):
                self.assertCountEqual([topic['topic_key'] for topic in condition['topics']], expected)

    def test_each_run_is_reused_across_qrels(self):
        def write_run(command, **kwargs):
            args = shlex.split(command)
            Path(get_arg(args, '--output')).touch()

        with (tempfile.TemporaryDirectory() as directory,
              redirect_stdout(StringIO()),
              patch.object(base, 'run_command', side_effect=write_run) as retrieve,
              patch.object(base, 'run_eval_command', return_value=0.5) as evaluate):
            base.run_conditions('msmarco-v2.1-doc-segmented', msmarco.get_run_command, condition='bm25-slim', directory=directory)
        self.assertEqual(retrieve.call_count, 2)
        qrels_by_run = {}
        for call in evaluate.call_args_list:
            qrels, run = shlex.split(call.args[0])[-2:]
            qrels_by_run.setdefault(Path(run).name, set()).add(qrels)
        self.assertEqual(qrels_by_run, {
            'run.msmarco-v2.1-doc-segmented.bm25-slim.rag24.test.txt': {'rag24.test', 'rag24.test-umbrela-all'},
            'run.msmarco-v2.1-doc-segmented.bm25-slim.rag25.test.txt': {'rag25.test', 'rag25.test-umbrela2'},
        })


class TestOdqa(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.conditions = load_conditions('odqa')

    def commands(self, name, directory='runs'):
        entry = self.conditions[name]
        topic = next((topic for topic in entry['topics'] if topic['dataset'] == 'nq'), None)
        self.assertIsNotNone(topic, f'Missing NQ topic for ODQA condition {name}')
        output, command = odqa.get_run_command('odqa', entry, topic, directory)
        return output, [shlex.split(step) for step in shlex.split(command)[2].split(' &&\n')]

    def test_gar_fusion_uses_component_outputs(self):
        output, commands = self.commands('GarT5-RRF')
        *components, fusion, conversion = commands
        inputs = fusion[fusion.index('--runs') + 1:fusion.index('--output')]
        self.assertEqual(inputs, [get_arg(cmd, '--output') for cmd in components])
        self.assertEqual(get_arg(conversion, '--input'), get_arg(fusion, '--output'))
        self.assertEqual(get_arg(conversion, '--output'), output)

    def test_final_fusion_uses_dpr_and_gar_outputs(self):
        _, commands = self.commands('GarT5RRF-DKRR-RRF')
        self.assertIn('runs/run.odqa.DPR-DKRR.nq-test.txt', commands[0])
        self.assertIn('runs/run.odqa.GarT5-RRF.nq-test.fusion.txt', commands[0])

    def test_chain_executes_in_order_and_stops_on_failure(self):
        topic = {'topic_key': 'nq-test'}
        for first, success in [('touch $run', True), ('false', False)]:
            with self.subTest(first=first), tempfile.TemporaryDirectory(prefix='runs with spaces ') as directory:
                entry = {'name': 'test', 'command': first + ' && cp $run $output'}
                output, cmd = odqa.get_run_command('odqa', entry, topic, directory)
                run = Path(directory) / 'run.odqa.test.nq-test.txt'
                if not success:
                    # A stale run would let conversion succeed if the chain continued.
                    run.touch()
                result = subprocess.run(shlex.split(cmd), check=False)
                self.assertEqual(result.returncode == 0, success)
                self.assertEqual(Path(output).exists(), success)

    def test_conversion_topics_and_index(self):
        output, commands = self.commands('BM25-k1_0.9_b_0.4_dpr-topics', 'runs with && $special')
        args = commands[-1]
        self.assertEqual(get_arg(args, '--input'), 'runs with && $special/run.odqa.BM25-k1_0.9_b_0.4_dpr-topics.dpr-nq-test.txt')
        self.assertEqual(get_arg(args, '--output'), output)
        self.assertEqual(get_arg(args, '--topics'), 'dpr-nq-test')
        self.assertEqual(get_arg(args, '--index'), 'wikipedia-dpr-100w')

    def test_cli_listing_and_dry_run(self):
        output = dry_run('odqa', 'BM25-k1_0.9_b_0.4')
        self.assertIn('Top1000', output)
        self.assertIn('--hits 1000', output)

        output = run_2cr('odqa', '--list-conditions')
        self.assertIn('BM25-k1_0.9_b_0.4', output.splitlines())

    def test_report_quotes_run_directory(self):
        html = generate_report(odqa, 'runs with spaces')
        run = 'runs with spaces/run.odqa.BM25-k1_0.9_b_0.4.nq-test'
        self.assertIn(f"--input '{run}.txt'", html)
        self.assertIn(f"--output '{run}.json'", html)
        self.assertIn(f"--retrieval '{run}.json' --topk 1000", html)


if __name__ == '__main__':
    unittest.main()
