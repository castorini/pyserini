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
import shlex
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import patch

import yaml


msmarco = importlib.import_module('pyserini.2cr.msmarco')
base = importlib.import_module('pyserini.2cr._base')


class TestMsmarco(unittest.TestCase):
    @staticmethod
    def config():
        return yaml.safe_dump({'conditions': [{
            'name': 'bm25',
            'display': 'BM25',
            'command': 'python -m pyserini.search.lucene --topics $topics --output $output',
            'topics': [{
                'display': label,
                'topic_key': 'rag24.test',
                'eval_key': qrels,
                'metric_definitions': {'nDCG@20': '-c -m ndcg_cut.20'},
                'scores': [{'nDCG@20': 0.5}],
            } for label, qrels in (('NIST', 'rag24.test'), ('Umbrela', 'rag24.test-umbrela-all'))],
        }]})

    def test_v2_passage_topic_coverage(self):
        config = yaml.safe_load(msmarco.read_file('msmarco-v2-passage.yaml'))
        expected = ('msmarco-v2-passage-dev', 'msmarco-v2-passage-dev2', 'dl21', 'dl22', 'dl23')
        for condition in config['conditions']:
            with self.subTest(condition=condition['name']):
                self.assertCountEqual([topic['topic_key'] for topic in condition['topics']], expected)

    def test_shared_run_is_retrieved_once_and_evaluated_against_both_qrels(self):
        def write_run(command, **kwargs):
            tokens = shlex.split(command)
            Path(tokens[tokens.index('--output') + 1]).touch()

        with tempfile.TemporaryDirectory() as directory, redirect_stdout(StringIO()), \
                patch.object(base, 'read_file', return_value=self.config()), \
                patch.object(base, 'run_command', side_effect=write_run) as retrieve, \
                patch.object(base, 'run_eval_command', return_value=0.5) as evaluate:
            base.run_conditions('msmarco-v2.1-doc-segmented', msmarco.get_run_command,
                                condition=None, directory=directory)
        retrieve.assert_called_once()
        commands = [call.args[0].split() for call in evaluate.call_args_list]
        self.assertEqual([command[-2] for command in commands], ['rag24.test', 'rag24.test-umbrela-all'])
        self.assertEqual(commands[0][-1], commands[1][-1])


if __name__ == '__main__':
    unittest.main()
