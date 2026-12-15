import importlib
import re
from argparse import Namespace
from html import unescape
import shlex
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

odqa = importlib.import_module('pyserini.2cr.odqa')


class TestOdqaExecution(unittest.TestCase):
    def setUp(self):
        self.config = yaml.safe_load(odqa.read_file('odqa.yaml'))

    def entry(self, name):
        return next(e for e in self.config['conditions'] if e['name'] == name)

    def commands(self, entry, topic, directory):
        output, command = odqa.get_run_command('odqa', entry, topic, directory)
        lexer = shlex.shlex(shlex.split(command)[2], posix=True, punctuation_chars='&')
        lexer.whitespace_split = True
        commands = [[]]
        for token in lexer:
            if token == '&&':
                commands.append([])
            else:
                commands[-1].append(token)
        return output, [shlex.join(args) for args in commands]

    def test_fusion_uses_required_input_depth(self):
        entry = self.entry('GarT5-RRF')
        output, commands = self.commands(entry, entry['topics'][1], 'runs')
        self.assertEqual(len(commands), 5)
        self.assertTrue(all('--hits 1000' in cmd for cmd in commands[:3]))
        self.assertIn('--k 1000', commands[3])
        self.assertIn('--input runs/run.odqa.GarT5-RRF.nq-test.fusion.txt', commands[-1])

    def test_final_fusion_uses_1000_hit_inputs_and_requested_cutoff(self):
        entry = self.entry('GarT5RRF-DKRR-RRF')
        output, commands = self.commands(entry, entry['topics'][1], 'runs')
        command = commands[0]
        self.assertIn('DPR-DKRR.nq-test.txt', command)
        self.assertIn('GarT5-RRF.nq-test.fusion.txt', command)
        self.assertTrue(command.endswith('--k 1000'))
        self.assertTrue(output.endswith('.fusion.json'))

    def test_chain_executes_in_order_and_stops_on_failure(self):
        for fail in (False, True):
            with self.subTest(fail=fail), tempfile.TemporaryDirectory(dir='tmp') as directory:
                # Include spaces and shell syntax in paths to check substitution and quoting.
                runfile = Path(directory) / 'run with spaces.txt'
                jsonfile = Path(directory) / 'run.odqa.test.nq-test.json'
                runfile.write_text('existing')
                def command(script, *args):
                    return shlex.join([sys.executable, '-c', script]) + ' ' + ' '.join(args)
                first = command('import sys; from pathlib import Path; '
                                'Path(sys.argv[1]).write_text("retrieved"); '
                                f'sys.exit({int(fail)})', shlex.quote(str(runfile)))
                second = command('import sys; from pathlib import Path; '
                                 'assert Path(sys.argv[1]).read_text() == "retrieved"; '
                                 'Path(sys.argv[2]).write_text("converted")', shlex.quote(str(runfile)), '$output')
                entry = {'name': 'test', 'command': first + ' && ' + second}
                topic = {'topic_key': 'nq-test',
                         'scores': [{'Top5': 0.5, 'Top500': 0.8}]}
                output, cmd = odqa.get_run_command('odqa', entry, topic, directory)
                self.assertEqual(output, str(jsonfile))
                if fail:
                    with self.assertRaises(subprocess.CalledProcessError):
                        subprocess.run(shlex.split(cmd), check=True)
                    self.assertFalse(jsonfile.exists())
                else:
                    subprocess.run(shlex.split(cmd), check=True)
                    self.assertEqual(jsonfile.read_text(), 'converted')
                self.assertEqual(runfile.read_text(), 'retrieved')
                self.assertEqual(topic['scores'], [{'Top5': 0.5, 'Top500': 0.8}])

    def test_conversion_topics_and_index(self):
        entry = self.entry('BM25-k1_0.9_b_0.4_dpr-topics')
        output, commands = self.commands(entry, entry['topics'][1], 'runs with && $special')
        args = shlex.split(commands[-1])
        self.assertEqual(args[args.index('--input') + 1],
                         'runs with && $special/run.odqa.BM25-k1_0.9_b_0.4_dpr-topics.dpr-nq-test.txt')
        self.assertEqual(args[args.index('--output') + 1], output)
        self.assertIn('--topics dpr-nq-test', commands[-1])
        self.assertIn('--index wikipedia-dpr-100w', commands[-1])

    def test_schema_and_metric_definitions(self):
        for entry in self.config['conditions']:
            self.assertEqual(set(entry), {'name', 'display', 'command', 'topics'})
            for topic in entry['topics']:
                self.assertNotIn('command', topic)
                self.assertNotIn('output', topic)
                self.assertNotIn('report_key', topic)
                self.assertEqual(set(topic['metric_definitions']), set(topic['scores'][0]))
                command = shlex.split(odqa.get_eval_command(topic, 'Top20', 'run with spaces.json'))
                self.assertEqual(command[:3], ['python', '-m', 'pyserini.eval.evaluate_dpr_retrieval'])
                self.assertEqual(command[-2:], ['--topk', '20'])
                self.assertEqual(command[command.index('--retrieval') + 1], 'run with spaces.json')

    def test_model_hit_policy(self):
        for entry in self.config['conditions']:
            output, commands = self.commands(entry, entry['topics'][0], '')
            self.assertNotIn('.hits-', output)
            self.assertTrue(all('--hits 1000' in cmd or '--k 1000' in cmd
                                for cmd in commands[:-1]))

    def test_cli_defaults_to_all_thresholds(self):
        result = subprocess.run([
            sys.executable, '-m', 'pyserini.2cr.odqa',
            '--condition', 'BM25-k1_0.9_b_0.4', '--dry-run', '--print-commands',
        ], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        for metric in ('Top5', 'Top20', 'Top100', 'Top500', 'Top1000'):
            self.assertIn(metric, result.stdout)
        self.assertIn('--hits 1000', result.stdout.replace('\\\n', ''))
        self.assertNotIn('.hits-', result.stdout)

    def test_report_preserves_all_command_chains_and_evaluations(self):
        with tempfile.TemporaryDirectory(dir='tmp') as directory:
            report = Path(directory) / 'odqa.html'
            odqa.generate_report(Namespace(directory='runs with spaces', output=str(report)))
            sections = re.split(r'<!-- Condition: ([^>]+) -->', report.read_text())
            self.assertEqual(len(sections[1::2]), 7)
            for model, section in zip(sections[1::2], sections[2::2]):
                blocks = re.findall(r'<pre><code>(.*?)</code></pre>', section, re.S)
                self.assertEqual(len(blocks), 6, model)
                for chain, conversion, evaluation in zip(blocks[::3], blocks[1::3], blocks[2::3]):
                    self.assertIn('\\\n  ', unescape(chain))
                    self.assertIn('\\\n  --input', unescape(conversion))
                    commands = unescape(chain).replace('\\\n', '').strip().split(' &&\n')
                    self.assertEqual(len(commands), 4 if model == 'GarT5-RRF' else 1)
                    topic = next(t for t in self.entry(model)['topics']
                                 if t['dataset'] == ('nq' if chain == blocks[0] else 'tqa'))
                    _, runtime = odqa.get_run_command('odqa', self.entry(model), topic, 'runs with spaces')
                    expected_commands = shlex.split(runtime)[2].split(' &&\n')
                    self.assertEqual([shlex.split(cmd) for cmd in commands],
                                     [shlex.split(cmd) for cmd in expected_commands[:-1]])
                    self.assertNotIn('pyserini.eval.convert_trec_run_to_dpr_retrieval_run', chain)
                    conversion = shlex.split(unescape(conversion).replace('\\\n', '').strip())
                    self.assertEqual(conversion[:3], ['python', '-m', 'pyserini.eval.convert_trec_run_to_dpr_retrieval_run'])
                    self.assertTrue(conversion[conversion.index('--input') + 1].endswith('.txt'))
                    self.assertTrue(conversion[conversion.index('--output') + 1].endswith('.json'))
                    if model == 'GarT5RRF-DKRR-RRF':
                        self.assertIn('pyserini.fusion', commands[0])
                        self.assertIn('Generate the input runs', section)
                    else:
                        self.assertIn('pyserini.search.', commands[0])
                    evaluation = unescape(evaluation).replace('\\\n', '')
                    self.assertEqual(evaluation.count('pyserini.eval.evaluate_dpr_retrieval'), 5)
                    for k in (5, 20, 100, 500, 1000):
                        self.assertIn(f'--topk {k}', evaluation)
