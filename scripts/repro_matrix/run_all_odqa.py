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

import argparse
import subprocess
import sys

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Generate regression matrix for ODQA.')
    parser.add_argument('--dry-run', action='store_true', default=False, help='Show expected scores without executing retrieval or evaluation.')
    parser.add_argument('--print-commands', action='store_true', default=False, help='Print retrieval and evaluation commands.')
    parser.add_argument('--full-topk', action='store_true', default=False, help='Accepted for compatibility; all topk thresholds are always evaluated.')
    args = parser.parse_args()

    cmd = [sys.executable, '-m', 'pyserini.2cr.odqa', '--all', '--directory', 'runs/']

    if args.dry_run:
        cmd.append('--dry-run')
    if args.print_commands:
        cmd.append('--print-commands')

    sys.exit(subprocess.run(cmd, check=False).returncode)
