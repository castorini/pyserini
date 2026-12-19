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

from pyserini.eval.evaluate_dpr_retrieval import SimpleTokenizer, has_answers


class TestEvaluateDprRetrieval(unittest.TestCase):
    def test_ignore_answers_without_tokens(self):
        tokenizer = SimpleTokenizer()
        for blank in ['', '   ', '\u200b']:
            with self.subTest(blank=blank):
                answers = [blank, 'Ottawa']
                self.assertFalse(has_answers('Toronto is a city.', answers, tokenizer))
                self.assertTrue(
                    has_answers('The capital is Ottawa.', answers, tokenizer)
                )

    def test_ignore_empty_regex_answer(self):
        tokenizer = SimpleTokenizer()
        answers = ['', r'^Ottawa\b']
        self.assertFalse(
            has_answers('Toronto is a city.', answers, tokenizer, regex=True)
        )
        self.assertTrue(
            has_answers('Ottawa is the capital.', answers, tokenizer, regex=True)
        )
        self.assertTrue(has_answers('a city', [' '], tokenizer, regex=True))


if __name__ == '__main__':
    unittest.main()
