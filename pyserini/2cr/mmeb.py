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
import os
import sys
from collections import defaultdict
from shlex import quote
from string import Template

import yaml

from ._base import (
    RETRIEVAL_DEFAULTS,
    format_eval_command,
    format_run_command,
    get_condition_names,
    read_file,
    run_conditions,
)

# Column order of the HTML report: s1-s4 hold the first condition's scores, s5-s8 the second's.
REPORT_CONDITIONS = ['vlm2vec-v2.0', 'gme-qwen2-vl-2b-instruct']
REPORT_METRICS = ['nDCG@5', 'nDCG@10', 'R@5', 'R@10']


def generate_report(args):
    html_template = read_file('mmeb_html.template')
    row_template = read_file('mmeb_html_row.template')
    config = yaml.safe_load(read_file('mmeb.yaml'))

    # Each table is keyed by dataset, then condition name.
    scores = defaultdict(dict)
    commands = defaultdict(dict)
    eval_commands = defaultdict(dict)

    for condition in config['conditions']:
        name = condition['name']
        for topic_set in condition['topics']:
            dataset = topic_set['dataset']
            runfile, cmd = get_run_command('mmeb', condition, topic_set, args.directory)
            expected = topic_set['scores'][0]

            scores[dataset][name] = expected
            commands[dataset][name] = format_run_command(cmd)
            eval_commands[dataset][name] = '\n\n'.join(
                format_eval_command(f'python -m pyserini.eval.trec_eval {topic_set["metric_definitions"][metric]} '
                                    f'{topic_set["eval_key"]} {quote(runfile)}')
                for metric in expected)

    rows = []
    for row_cnt, dataset in enumerate(sorted(scores), start=1):
        cells = [f'{scores[dataset][name][metric]:.4f}' for name in REPORT_CONDITIONS for metric in REPORT_METRICS]
        rows.append(Template(row_template).substitute(
            {f's{i}': cell for i, cell in enumerate(cells, start=1)},
            row_cnt=row_cnt,
            dataset=dataset,
            cmd1=commands[dataset][REPORT_CONDITIONS[0]],
            cmd2=commands[dataset][REPORT_CONDITIONS[1]],
            eval_cmd1=eval_commands[dataset][REPORT_CONDITIONS[0]],
            eval_cmd2=eval_commands[dataset][REPORT_CONDITIONS[1]]))

    with open(args.output, 'w') as out:
        out.write(Template(html_template).substitute(title='Pyserini: MMEB', rows='\n'.join(rows)))


def get_run_command(collection, condition, topic_set, directory=''):
    dataset = topic_set['dataset']
    runfile = os.path.join(directory, f'run.{collection}-visdoc-{dataset}.{condition["name"]}.txt')
    command = Template(condition['command']).substitute(
        RETRIEVAL_DEFAULTS,
        dataset=dataset,
        topics=quote(topic_set['topic_key']),
        output=quote(runfile))

    return runfile, command


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Run reproductions for MMEB Visual Document datasets.')
    parser.add_argument('--generate-report', action='store_true', default=False, help='Generate report.')
    parser.add_argument('--output', type=str, help='File to store report.', required=False)
    parser.add_argument('--list-conditions', action='store_true', default=False, help='List available conditions.')
    parser.add_argument('--all', action='store_true', default=False, help='Run all conditions.')
    parser.add_argument('--condition', type=str, help='Condition to run.', required=False)
    parser.add_argument('--directory', type=str, help='Base directory.', default='', required=False)
    parser.add_argument('--dry-run', action='store_true', default=False, help='Show expected scores without executing retrieval or evaluation.')
    parser.add_argument('--print-commands', action='store_true', default=False, help='Print retrieval and evaluation commands.')
    args = parser.parse_args()

    if args.generate_report:
        if not args.output:
            parser.error('Must specify report filename with --output.')

        generate_report(args)
        sys.exit()

    condition_names = get_condition_names('mmeb.yaml')

    if args.list_conditions:
        print('\n'.join(condition_names))
        sys.exit()

    if not args.all and not args.condition:
        parser.error('Must specify --condition or --all.')

    if args.condition and args.condition not in condition_names:
        parser.error(f'Unknown condition: {args.condition}')

    if args.all and args.condition:
        parser.error('Specify either --all or --condition.')

    run_conditions('mmeb', get_run_command,
                   condition=args.condition, directory=args.directory,
                   dry_run=args.dry_run, print_commands=args.print_commands)
