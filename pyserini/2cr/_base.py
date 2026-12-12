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

import importlib.resources
import os
import tempfile
import time
from datetime import UTC, datetime
from decimal import Decimal
from enum import Enum
from shlex import quote

import yaml
from pyserini.util import run_command

fail_str = '\033[91m[FAIL]\033[0m'
ok_str = '[OK]'
okish_str = '\033[94m[OKish]\033[0m'


RETRIEVAL_DEFAULTS = {
    'dense_threads': 16,
    'dense_batch_size': 512,
    'sparse_threads': 16,
    'sparse_batch_size': 128,
}


# Shared policy on the 0–1 scale, matching Anserini's absent-tolerance path.
NUMERICAL_TOLERANCE = 1e-9
OKISH_THRESHOLD = 0.0002


class ReproductionStatus(Enum):
    OK = 'OK'
    OKISH = 'OKish'
    FAIL = 'FAIL'


def compare_reproduction_score(observed: float, expected: float) -> ReproductionStatus:
    """Classify scores on the 0–1 scale without rounding.

    Policy: https://github.com/castorini/pyserini/issues/2675

    Callers must normalize percentage scores before comparison. Differences up to
    NUMERICAL_TOLERANCE (1e-9, inclusive) are OK. Otherwise, improvements or
    differences strictly below OKISH_THRESHOLD (0.0002) are OKish; all other
    results fail. There is no relative or configurable tolerance.

    Compare decimal string representations to avoid binary subtraction artifacts
    at the thresholds (e.g., 0.5002 - 0.5000). No fixed-decimal rounding is applied.
    """
    delta = abs(Decimal(str(observed)) - Decimal(str(expected)))
    if delta <= Decimal(str(NUMERICAL_TOLERANCE)):
        return ReproductionStatus.OK
    if observed > expected or delta < Decimal(str(OKISH_THRESHOLD)):
        return ReproductionStatus.OKISH
    return ReproductionStatus.FAIL


def format_reproduction_status(status: ReproductionStatus, expected: float, *, precision: int = 4) -> str:
    """Format a status label and, for non-OK results, the expected score in its display units."""
    if status is ReproductionStatus.OK:
        return ok_str
    label = okish_str if status is ReproductionStatus.OKISH else fail_str
    return f'{label} expected {expected:.{precision}f}'


def read_file(filename):
    with importlib.resources.files('pyserini.2cr').joinpath(filename).open('r') as f:
        return f.read()


def get_condition_names(yaml_filename):
    """Return runnable condition names from a packaged YAML resource."""
    config = yaml.safe_load(read_file(yaml_filename))
    return [condition['name'] for condition in config['conditions']]


def format_run_command(raw):
    # Format hybrid commands differently.
    if 'pyserini.search.hybrid' in raw:
        return raw.replace('dense', '\\\n  dense ') \
                .replace('--encoder', '\\\n         --encoder') \
                .replace('sparse', '\\\n  sparse') \
                .replace('fusion', '\\\n  fusion') \
                .replace('run --', '\\\n  run    --') \
                .replace('--topics ', '\\\n         --topics ') \
                .replace('--output ', '\\\n         --output ')

    options = (
        '--bm25',
        '--encoded-corpus ',
        '--encoded-queries ',
        '--encoder ',
        '--encoder-class ',
        '--hits ',
        '--impact',
        '--index ',
        '--lang ',
        '--language ',
        '--method ',
        '--onnx-encoder ',
        '--output ',
        '--output-format ',
        '--pretokenized',
        '--query-prefix ',
        '--runs ',
        '--runtag ',
        '--threads ',
        '--topics ',
        '--topics-format '
    )
    for option in options:
        raw = raw.replace(option, '\\\n  ' + option)
    return raw


def format_eval_command(raw):
    return raw.replace('-c ', '\\\n  -c ') \
        .replace(raw.split()[-1], f'\\\n  {raw.split()[-1]}')


def get_trec_eval_command(topic_set, metric, runfile):
    return f'python -m pyserini.eval.trec_eval {topic_set["metric_definitions"][metric]} {topic_set["eval_key"]} {quote(runfile)}'


def run_eval_command(eval_cmd):
    """Run an evaluation command and return the aggregate score from its trec_eval-format output."""
    for line in run_command(eval_cmd).stdout.split('\n'):
        parts = line.split('\t')
        if len(parts) == 3 and parts[1] == 'all':
            return round(float(parts[2]), 4)

    return 0.0


def run_dpr_retrieval_eval_and_return_metric(defs, json_file):
    """Generate dpr retrieval evaluation scores

    Args:
        defs: topk definitions (e.g., '--topk 5 20')
        json_file: dpr retrieval json file

    Returns:
        topk: a dictionary of topk scores (e.g., {"Top5": <score>})
    """
    eval_cmd = f'python -m pyserini.eval.evaluate_dpr_retrieval --retrieval {json_file} {defs} '
    result = run_command(eval_cmd)
    eval_stdout = result.stdout
    topk = {}
    for line in eval_stdout.split('\n'):
        parts = line.split('\t')
        if len(parts) == 2 and 'accuracy' in parts[1]:
            topk.update({parts[0]:round(float(parts[1][10:])*100, 4)})
    return topk


def convert_trec_run_to_dpr_retrieval_json(topics,index,runfile,output):
    """Convert trec runfile to dpr retrieval json file

    Args:
        topics: topics field
        index: index field
        runfile: input runfile
        output: output jsonfile

    Returns:
        exit status: exit status
    """
    cmd = f'python -m pyserini.eval.convert_trec_run_to_dpr_retrieval_run --topics {topics} --index {index} --input {runfile} --output {output}'
    return run_command(cmd, capture_output=False).returncode


def run_fusion(run_ls, output, k):
    """run fusion command and return status code

    Args:
        run_ls: a list of runfile paths
        output: output path
        k: topk value

    Returns:
        status code: status code
    """
    run_files = ' '.join(run_ls)
    cmd = f'python -m pyserini.fusion --runs {run_files} --output {output} --k {k}'
    return run_command(cmd, capture_output=False).returncode


def run_conditions(collection, get_run_command, *, condition, directory='',
                   dry_run=False, print_commands=False, get_eval_command=get_trec_eval_command,
                   stage_runfile=False):
    """Run the named condition, or all conditions when condition is None, and display per-topic scores.

    With stage_runfile=True, retrieval writes to a temporary directory beside the final runfile.
    Only a successful retrieval publishes the file for subsequent runs to reuse.

    get_eval_command(topic_set, metric, runfile) returns the command that evaluates one metric; the
    command must report the score as a trec_eval aggregate line.
    """
    start = time.time()

    yaml_data = yaml.safe_load(read_file(f'{collection}.yaml'))
    for entry in yaml_data['conditions']:
        if condition is not None and entry['name'] != condition:
            continue

        name = entry['name']
        display = entry['display']
        print(f'# Running condition "{name}": {display}\n')
        for topic_set in entry['topics']:
            print(f'  - {topic_set["display"]}\n')

            runfile, cmd = get_run_command(collection, entry, topic_set, directory)

            if not os.path.exists(runfile) and not dry_run:
                parent = os.path.dirname(runfile) or '.'
                os.makedirs(parent, exist_ok=True)
                if stage_runfile:
                    with tempfile.TemporaryDirectory(dir=parent) as tmp:
                        staged, retrieve = get_run_command(collection, entry, topic_set, tmp)
                        run_command(retrieve, capture_output=False, check=True)
                        os.replace(staged, runfile)
                else:
                    run_command(cmd, capture_output=False, check=True)

            eval_commands = []
            for expected in topic_set['scores']:
                for metric, expected_value in expected.items():
                    expected_score = float(expected_value)
                    eval_cmd = get_eval_command(topic_set, metric, runfile)
                    if dry_run:
                        print(f'    {metric:7}: {expected_score:.4f}')
                    elif os.path.exists(runfile):
                        score = run_eval_command(eval_cmd)
                        status = compare_reproduction_score(score, expected_score)
                        result_str = format_reproduction_status(status, expected_score)
                        print(f'    {metric:7}: {score:.4f} {result_str}')
                    else:
                        continue

                    eval_commands.append(eval_cmd)

            if print_commands:
                commands = format_run_command(cmd)
                if eval_commands:
                    commands += '\n\n' + '\n'.join(eval_commands)
                print(f'\n```bash\n{commands}\n```')
            print()

    end = time.time()
    start_str = datetime.fromtimestamp(start, tz=UTC).strftime('%Y-%m-%d %H:%M:%S')
    end_str = datetime.fromtimestamp(end, tz=UTC).strftime('%Y-%m-%d %H:%M:%S')

    print(f'Start time: {start_str}')
    print(f'End time: {end_str}')
    print(f'Total elapsed time: {end - start:.0f}s ~{(end - start)/3600:.1f}hr')
