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


class TestMmeb(unittest.TestCase):
    def test_condition_dry_run(self):
        result = subprocess.run([
            sys.executable, '-m', 'pyserini.2cr.mmeb',
            '--condition', 'vlm2vec-v2.0',
            '--dry-run', '--print-commands',
        ], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('--topics mmeb-visdoc-ViDoRe_arxivqa-test', result.stdout)
        self.assertIn('--topics mmeb-visdoc-VisRAG_ChartQA-train', result.stdout)
        self.assertIn('mmeb-visdoc-ViDoRe_arxivqa-test run.mmeb-visdoc-ViDoRe_arxivqa.vlm2vec-v2.0.txt', result.stdout)
        self.assertNotIn('gme-qwen2-vl-2b-instruct', result.stdout)
