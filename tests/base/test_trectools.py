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

import filecmp
import os
import subprocess
import tempfile
import unittest

from pyserini.search import get_qrels_file
from pyserini.trectools import Qrels, RescoreMethod, TrecRun


class TestTrecTools(unittest.TestCase):
    def setUp(self):
        # The current directory depends on if you're running inside an IDE or from command line.
        curdir = os.getcwd()
        if curdir.endswith('base'):
            self.root = '../../'
        else:
            self.root = '.'

        self.output_path = os.path.join(self.root, 'output_test_trectools.txt')

    @property
    def qrels_path(self):
        return get_qrels_file('covid-round1')

    def test_trec_run_read(self):
        input_path = os.path.join(self.root, 'tests/resources/simple_trec_run_read.txt')
        verify_path = os.path.join(self.root, 'tests/resources/simple_trec_run_read_verify.txt')

        run = TrecRun(filepath=input_path)
        run.save_to_txt(self.output_path)
        self.assertTrue(filecmp.cmp(verify_path, self.output_path))

    def test_trec_run_topics(self):
        input_path = os.path.join(self.root, 'tests/resources/simple_trec_run_msmarco_doc1.txt')

        run = TrecRun(filepath=input_path)
        self.assertEqual(run.topics(), {320792, 174249, 1090270, 1101279})

        for topic in run.topics():
            self.assertEqual(len(run.get_docs_by_topic(topic)), 5)

    def test_simple_qrels(self):
        qrels = Qrels(self.qrels_path)
        self.assertEqual(len(qrels.get_docids(topic=1, relevance_grades=[1, 2])), 101)
        self.assertEqual(len(qrels.get_docids(topic=1, relevance_grades=[2])), 56)
        self.assertEqual(len(qrels.get_docids(topic=1, relevance_grades=[1])), 45)

    def test_discard_qrels(self):
        run = TrecRun(os.path.join(self.root, 'tests/resources/simple_trec_run_filter.txt'))
        qrels = Qrels(self.qrels_path)

        run.discard_qrels(qrels, clone=False).save_to_txt(output_path=self.output_path)
        self.assertTrue(filecmp.cmp(os.path.join(self.root, 'tests/resources/simple_trec_run_remove_verify.txt'), self.output_path))

    def test_retain_qrels(self):
        run = TrecRun(os.path.join(self.root, 'tests/resources/simple_trec_run_filter.txt'))
        qrels = Qrels(self.qrels_path)

        run.retain_qrels(qrels, clone=True).save_to_txt(output_path=self.output_path)
        self.assertTrue(filecmp.cmp(os.path.join(self.root, 'tests/resources/simple_trec_run_keep_verify.txt'), self.output_path))

    def test_filter_qrels_numeric_docids(self):
        with tempfile.TemporaryDirectory() as tmp:
            run_path = os.path.join(tmp, 'run.txt')
            qrels_path = os.path.join(tmp, 'qrels.txt')
            with open(run_path, 'w') as f:
                f.write('1 Q0 7067032 1 10.0 run\n1 Q0 0042 2 9.0 run\n1 Q0 555 3 8.0 run\n')
            with open(qrels_path, 'w') as f:
                f.write('1 0 7067032 1\n1 0 0042 1\n')

            run = TrecRun(run_path)
            qrels = Qrels(qrels_path)

            self.assertEqual(run.retain_qrels(qrels).run_data['docid'].tolist(), ['7067032', '0042'])
            self.assertEqual(run.discard_qrels(qrels).run_data['docid'].tolist(), ['555'])

    def test_normalize_scores(self):
        run = TrecRun(os.path.join(self.root, 'tests/resources/simple_trec_run_fusion_1.txt'))
        run.rescore(RescoreMethod.NORMALIZE).save_to_txt(self.output_path)
        self.assertTrue(filecmp.cmp(os.path.join(self.root, 'tests/resources/simple_trec_run_normalize_verify.txt'), self.output_path))

    def test_rrf_depth_ignores_row_order(self):
        from io import StringIO
        from pyserini.fusion import reciprocal_rank_fusion

        rows = ['q Q0 A 1 9 run', 'q Q0 B 2 8 run']
        other = TrecRun(StringIO('q Q0 C 1 1 other\n'))
        for order in (rows, rows[::-1]):
            run = TrecRun(StringIO('\n'.join(order) + '\n'))
            fused = reciprocal_rank_fusion([run, other], depth=1)
            self.assertEqual(sorted(fused.run_data['docid'].tolist()), ['A', 'C'])

    def test_interpolation_and_average_depth_ignore_row_order(self):
        from io import StringIO
        from pyserini.fusion import average, interpolation

        other = TrecRun(StringIO('q Q0 C 1 1 other\n'))
        # Distinct scores, and tied scores where the rank decides
        for rows in (['q Q0 A 1 9 run', 'q Q0 B 2 8 run'], ['q Q0 A 1 5 run', 'q Q0 B 2 5 run']):
            for order in (rows, rows[::-1]):
                with self.subTest(rows=order):
                    run = TrecRun(StringIO('\n'.join(order) + '\n'))
                    for fused in (interpolation([run, other], depth=1), average([run, other], depth=1)):
                        self.assertEqual(sorted(fused.run_data['docid'].tolist()), ['A', 'C'])

    # This and the next test case go together - to keep and to remove unjudged docs.
    def test_unjudged_keep(self):
        run_path = os.path.join(self.root, 'tests/resources/simple_trec_run_filter.txt')
        results = subprocess.check_output(
            f'python -m pyserini.eval.trec_eval -m ndcg_cut.5,10 -m judged.5,10 {self.qrels_path} {run_path}', shell=True)
        results = '\n'.join(results.decode('utf-8').split('\n')[-6:])
        with open(self.output_path, 'w') as writer:
            writer.write(results)
        self.assertTrue(filecmp.cmp(os.path.join(self.root, 'tests/resources/simple_trec_run_unjudged_keep.txt'), self.output_path))

    def test_remove_undjudged(self):
        run_path = os.path.join(self.root, 'tests/resources/simple_trec_run_filter.txt')
        results = subprocess.check_output(f'python -m pyserini.eval.trec_eval -m ndcg_cut.5,10 -m judged.5,10 {self.qrels_path} {run_path} -remove-unjudged', shell=True)
        results = '\n'.join(results.decode('utf-8').split('\n')[-6:])
        with open(self.output_path, 'w') as writer:
            writer.write(results)
        self.assertTrue(filecmp.cmp(os.path.join(self.root, 'tests/resources/simple_trec_run_unjudged_remove.txt'), self.output_path))

    def tearDown(self):
        if os.path.exists(self.output_path):
            os.remove(self.output_path)


if __name__ == '__main__':
    unittest.main()
