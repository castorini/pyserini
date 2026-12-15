import importlib
import re
from argparse import Namespace
from collections import Counter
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

    def test_gar_fusion_uses_component_outputs(self):
        entry = self.entry('GarT5-RRF')
        output, commands = self.commands(entry, entry['topics'][1], 'runs')
        fusion = shlex.split(commands[-2])
        inputs = fusion[fusion.index('--runs') + 1:fusion.index('--output')]
        outputs = [shlex.split(cmd)[shlex.split(cmd).index('--output') + 1] for cmd in commands[:-2]]
        self.assertEqual(inputs, outputs)
        conversion = shlex.split(commands[-1])
        self.assertEqual(conversion[conversion.index('--input') + 1], fusion[fusion.index('--output') + 1])
        self.assertEqual(conversion[conversion.index('--output') + 1], output)

    def test_final_fusion_uses_dpr_and_gar_outputs(self):
        entry = self.entry('GarT5RRF-DKRR-RRF')
        output, commands = self.commands(entry, entry['topics'][1], 'runs')
        command = commands[0]
        self.assertIn('DPR-DKRR.nq-test.txt', command)
        self.assertIn('GarT5-RRF.nq-test.fusion.txt', command)

    def test_chain_executes_in_order_and_stops_on_failure(self):
        for fail in (False, True):
            with self.subTest(fail=fail), tempfile.TemporaryDirectory(dir='tmp') as directory:
                # Exercise the generated shell chain without downloading indexes or models.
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

    def test_conversion_topics_and_index(self):
        entry = self.entry('BM25-k1_0.9_b_0.4_dpr-topics')
        output, commands = self.commands(entry, entry['topics'][1], 'runs with && $special')
        args = shlex.split(commands[-1])
        self.assertEqual(args[args.index('--input') + 1],
                         'runs with && $special/run.odqa.BM25-k1_0.9_b_0.4_dpr-topics.dpr-nq-test.txt')
        self.assertEqual(args[args.index('--output') + 1], output)
        self.assertIn('--topics dpr-nq-test', commands[-1])
        self.assertIn('--index wikipedia-dpr-100w', commands[-1])

    def test_cli_listing_and_dry_run(self):
        result = subprocess.run([
            sys.executable, '-m', 'pyserini.2cr.odqa',
            '--condition', 'BM25-k1_0.9_b_0.4', '--dry-run', '--print-commands',
        ], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        for metric in ('Top5', 'Top20', 'Top100', 'Top500', 'Top1000'):
            self.assertIn(metric, result.stdout)
        self.assertIn('--hits 1000', result.stdout.replace('\\\n', ''))

        result = subprocess.run([
            sys.executable, '-m', 'pyserini.2cr.odqa', '--list-conditions',
        ], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.splitlines(), [entry['name'] for entry in self.config['conditions']])

    def test_report_preserves_executable_commands(self):
        with tempfile.TemporaryDirectory(dir='tmp') as directory:
            report = Path(directory) / 'odqa.html'
            odqa.generate_report(Namespace(directory='runs with spaces', output=str(report)))
            displayed = []
            for block in re.findall(r'<pre>\s*<code>(.*?)</code>\s*</pre>', report.read_text(), re.S):
                for line in unescape(block).replace('\\\n', '').splitlines():
                    command = line.strip().removesuffix('&&').strip()
                    if command:
                        args = shlex.split(command)
                        if args[:3] != ['python', '-m', 'pyserini.2cr.odqa']:
                            displayed.append(tuple(args))
            expected = []
            for entry in self.config['conditions']:
                for topic in entry['topics']:
                    output, commands = self.commands(entry, topic, 'runs with spaces')
                    expected.extend(tuple(shlex.split(cmd)) for cmd in commands)
                    expected.extend(tuple(shlex.split(odqa.get_eval_command(topic, metric, output)))
                                    for scores in topic['scores'] for metric in scores)
            self.assertEqual(Counter(displayed), Counter(expected))
