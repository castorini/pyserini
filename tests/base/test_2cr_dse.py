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

import subprocess
import sys
import unittest


class TestDse(unittest.TestCase):
    def test_condition_dry_run(self):
        result = subprocess.run([
            sys.executable, '-m', 'pyserini.2cr.dse',
            '--condition', 'dse',
            '--dry-run', '--print-commands',
        ], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('--index wiki-ss.dse', result.stdout)
        self.assertIn('python -m pyserini.eval.evaluate_wiki_ss_run --run-file run.dse.dse.wiki-ss-nq.txt --k 20',
                      result.stdout)
        self.assertIn('python -m pyserini.eval.trec_eval -c -m ndcg_cut.10 slidevqa run.dse.dse.slidevqa.txt',
                      result.stdout)


if __name__ == '__main__':
    unittest.main()
