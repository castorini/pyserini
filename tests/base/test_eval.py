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

import os
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from unittest.mock import patch

from pyserini.eval.trec_eval import trec_eval
from pyserini.search import get_qrels_file


class TestTrecEval(unittest.TestCase):
    def setUp(self):
        # The current directory depends on if you're running inside an IDE or from command line.
        curdir = os.getcwd()
        if curdir.endswith('core'):
            self.root = '../../'
        else:
            self.root = '.'

        self.run_path = os.path.join(self.root, 'tests/resources/simple_trec_run_filter.txt')

    @property
    def qrels_path(self):
        return get_qrels_file('covid-round1')

    def test_aggeregated_scores(self):
        args = [
            '-c',
            '-m',
            'ndcg_cut.10',
            self.qrels_path,
            self.run_path,
        ]
        self.assertEqual(trec_eval(args), 0.055)

    def test_single_query_score(self):
        args = [
            '-c',
            '-q',
            '-m',
            'ndcg_cut.10',
            self.qrels_path,
            self.run_path,
        ]
        self.assertEqual(trec_eval(args, query_id='1'), 0.2201)

    def test_per_query_unaggeregated_scores(self):
        args = [
            '-c',
            '-q',
            '-m',
            'ndcg_cut.10',
            self.qrels_path,
            self.run_path,
        ]
        expected = {'1': 0.2201, '2': 0.0, '3': 0.0, '4': 0.0, 'all': 0.055}
        self.assertDictEqual(trec_eval(args, return_per_query_results=True), expected)

    def test_jvm_cgroup_warnings_are_redirected_to_stderr(self):
        warning = '[0.001s][warning][os,container] Cgroup memory controller path seems to have moved'
        padded_warning = '[0.002s][warning][os,container  ] Cgroup cpu controller path seems to have moved'
        per_query = 'ndcg_cut_10           \t1\t0.2201'
        aggregate = 'ndcg_cut_10           \tall\t0.0550'
        args = ['trec_eval', '-q', '-m', 'ndcg_cut.10', self.qrels_path, self.run_path]
        stdout, stderr = StringIO(), StringIO()
        with (
            patch('pyserini.eval.trec_eval.subprocess.Popen') as popen,
            redirect_stdout(stdout),
            redirect_stderr(stderr),
        ):
            popen.return_value.communicate.return_value = (
                f'{warning}\n{per_query}\n{padded_warning}\n{aggregate}\n'.encode(),
                b'',
            )
            results = trec_eval(args, return_per_query_results=True)

        self.assertEqual(results, {'1': 0.2201, 'all': 0.055})
        self.assertEqual(stdout.getvalue(), f'{per_query}\n{aggregate}\n')
        self.assertEqual(stderr.getvalue(), f'{warning}\n{padded_warning}\n')

    def test_judged_at_k_scores(self):
        args = [
            '-c',
            '-q',
            '-m',
            'judged.20',
            self.qrels_path,
            self.run_path,
        ]
        self.assertEqual(trec_eval(args), 0.5)

    def test_jar_directory_exists(self):
        import importlib.resources
        jar_directory = str(importlib.resources.files('pyserini') / 'resources' / 'jars')
        self.assertTrue(os.path.isdir(jar_directory))

if __name__ == '__main__':
    unittest.main()
