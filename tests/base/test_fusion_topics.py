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

import unittest
from io import StringIO

from pyserini.fusion import reciprocal_rank_fusion
from pyserini.trectools import TrecRun


class TestFusionTopics(unittest.TestCase):
    def test_same_topic_in_numeric_and_mixed_runs(self):
        numeric = TrecRun(StringIO('42 Q0 A 1 3.0 sparse\n'))
        mixed = TrecRun(StringIO('42 Q0 B 1 2.0 dense\n42 Q0 A 2 1.0 dense\nq1 Q0 C 1 2.0 dense\n'))

        for runs in ([numeric, mixed], [mixed, numeric]):
            with self.subTest(first=runs[0].run_data['tag'].iloc[0]):
                fused = reciprocal_rank_fusion(runs, k=1)
                self.assertEqual(len(fused.run_data), 2)
                self.assertEqual(fused.topics(), {'42', 'q1'})
                hit = fused.get_docs_by_topic('42').iloc[0]
                self.assertEqual(hit['docid'], 'A')
                self.assertAlmostEqual(hit['score'], 1 / 61 + 1 / 62)
                self.assertEqual(fused.get_docs_by_topic('q1')['docid'].tolist(), ['C'])

        self.assertEqual(numeric.topics(), {42})

    def test_distinct_text_topics_stay_separate(self):
        numeric = TrecRun(StringIO('42 Q0 A 1 3.0 sparse\n'))
        mixed = TrecRun(StringIO('042 Q0 B 1 2.0 dense\nq1 Q0 C 1 2.0 dense\n'))
        fused = reciprocal_rank_fusion([numeric, mixed])
        self.assertEqual(fused.topics(), {'42', '042', 'q1'})

    def test_numeric_topics_keep_their_order(self):
        run = TrecRun(StringIO('10 Q0 A 1 3.0 sparse\n2 Q0 B 1 2.0 sparse\n'))
        fused = reciprocal_rank_fusion([run, run])
        self.assertEqual(fused.run_data['topic'].tolist(), [2, 10])


if __name__ == '__main__':
    unittest.main()
