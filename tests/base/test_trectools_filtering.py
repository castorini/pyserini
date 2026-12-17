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

import tempfile
import unittest
from pathlib import Path

import pandas as pd

from pyserini.trectools import Qrels, TrecRun


class TestTrecToolsFiltering(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.directory = Path(self.temp.name)
        self.rows = [
            (1, 'Q0', 'a', 1, 10.0, 'run'),
            (1, 'Q0', 'b', 2, 9.0, 'run'),
            (2, 'Q0', 'a', 1, 8.0, 'run'),
            (2, 'Q0', 'c', 2, 7.0, 'run'),
            (3, 'Q0', 'e', 1, 6.0, 'run'),
        ]
        self.run_path = self.directory / 'run.txt'
        self.run_path.write_text(
            ''.join(' '.join(map(str, row)) + '\n' for row in self.rows),
            encoding='utf-8',
        )

    def _check_filter(self, method, judgments, expected_rows, clone, empty_run=False):
        qrels_path = self.directory / 'qrels.txt'
        qrels_path.write_text(judgments, encoding='utf-8')
        qrels = Qrels(str(qrels_path))
        run = TrecRun() if empty_run else TrecRun(str(self.run_path))
        original_run = run.run_data.copy(deep=True)
        original_qrels = qrels.qrels_data.copy(deep=True)

        filtered = getattr(run, method)(qrels, clone=clone)

        self.assertEqual(list(filtered.run_data.columns), TrecRun.columns)
        self.assertEqual(
            list(filtered.run_data.itertuples(index=False, name=None)), expected_rows
        )
        pd.testing.assert_frame_equal(qrels.qrels_data, original_qrels)
        if clone:
            self.assertIsNot(filtered, run)
            pd.testing.assert_frame_equal(run.run_data, original_run)
        else:
            self.assertIs(filtered, run)

    def test_discard_preserves_unjudged_topics(self):
        self._check_filter('discard_qrels', '1 0 a 1\n', self.rows[1:], clone=True)

    def test_discard_in_place_preserves_unjudged_topics(self):
        self._check_filter('discard_qrels', '1 0 a 1\n', self.rows[1:], clone=False)

    def test_retain_matches_both_topic_and_docid(self):
        self._check_filter('retain_qrels', '1 0 a 1\n', self.rows[:1], clone=True)

    def test_retain_in_place_matches_both_topic_and_docid(self):
        self._check_filter('retain_qrels', '1 0 a 1\n', self.rows[:1], clone=False)

    def test_discard_disjoint_topics_keeps_all_rows(self):
        self._check_filter('discard_qrels', '9 0 a 1\n', self.rows, clone=True)

    def test_discard_in_place_disjoint_topics_keeps_all_rows(self):
        self._check_filter('discard_qrels', '9 0 a 1\n', self.rows, clone=False)

    def test_retain_disjoint_topics_returns_empty_run(self):
        self._check_filter('retain_qrels', '9 0 a 1\n', [], clone=True)

    def test_retain_in_place_disjoint_topics_returns_empty_run(self):
        self._check_filter('retain_qrels', '9 0 a 1\n', [], clone=False)

    def test_discard_empty_qrels_keeps_all_rows(self):
        self._check_filter('discard_qrels', '', self.rows, clone=True)

    def test_discard_in_place_empty_qrels_keeps_all_rows(self):
        self._check_filter('discard_qrels', '', self.rows, clone=False)

    def test_retain_empty_qrels_returns_empty_run(self):
        self._check_filter('retain_qrels', '', [], clone=True)

    def test_retain_in_place_empty_qrels_returns_empty_run(self):
        self._check_filter('retain_qrels', '', [], clone=False)

    def test_discard_empty_run(self):
        self._check_filter('discard_qrels', '1 0 a 1\n', [], clone=True, empty_run=True)

    def test_discard_in_place_empty_run(self):
        self._check_filter(
            'discard_qrels', '1 0 a 1\n', [], clone=False, empty_run=True
        )

    def test_retain_empty_run(self):
        self._check_filter('retain_qrels', '1 0 a 1\n', [], clone=True, empty_run=True)

    def test_retain_in_place_empty_run(self):
        self._check_filter('retain_qrels', '1 0 a 1\n', [], clone=False, empty_run=True)

    def test_discard_when_all_topics_have_judgments(self):
        self._check_filter(
            'discard_qrels',
            '1 0 a 1\n2 0 c 0\n3 0 missing 0\n',
            [self.rows[1], self.rows[2], self.rows[4]],
            clone=True,
        )

    def test_discard_in_place_when_all_topics_have_judgments(self):
        self._check_filter(
            'discard_qrels',
            '1 0 a 1\n2 0 c 0\n3 0 missing 0\n',
            [self.rows[1], self.rows[2], self.rows[4]],
            clone=False,
        )

    def test_retain_when_all_topics_have_judgments(self):
        self._check_filter(
            'retain_qrels',
            '1 0 a 1\n2 0 c 0\n3 0 missing 0\n',
            [self.rows[0], self.rows[3]],
            clone=True,
        )

    def test_retain_in_place_when_all_topics_have_judgments(self):
        self._check_filter(
            'retain_qrels',
            '1 0 a 1\n2 0 c 0\n3 0 missing 0\n',
            [self.rows[0], self.rows[3]],
            clone=False,
        )


if __name__ == '__main__':
    unittest.main()
