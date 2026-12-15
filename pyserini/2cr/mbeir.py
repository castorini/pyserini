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
from collections import defaultdict
from shlex import quote
from string import Template

import yaml

from ._base import RETRIEVAL_DEFAULTS, format_run_command, get_condition_names, read_file, run_conditions

REPORT_CONDITIONS = ('clip-sf-large', 'blip-ff-large')
REPORT_METRICS = ('R@5', 'R@10', 'S@5', 'S@10')


def get_run_command(_collection, condition, topic_set, directory=''):
    dataset = topic_set['dataset'].replace('_', '-')
    scope = topic_set['scope']
    name = condition['name']
    runfile = os.path.join(directory, f'run.mbeir-{dataset}.{scope}.{name}.txt')
    command = Template(condition['command']).substitute(
        RETRIEVAL_DEFAULTS,
        index=quote(topic_set['index']),
        topics=quote(topic_set['topic_key']),
        output=quote(runfile))

    return runfile, command


def generate_report(args):
    html_template = read_file('mbeir_html.template')
    row_template = read_file('mbeir_html_row.template')
    config = yaml.safe_load(read_file('mbeir.yaml'))

    scores = defaultdict(dict)
    commands = defaultdict(dict)
    eval_commands = defaultdict(dict)

    for condition in config['conditions']:
        name = condition['name']
        for topic_set in condition['topics']:
            display = topic_set['display']
            runfile, command = get_run_command('mbeir', condition, topic_set, args.directory)
            expected = {metric: score for group in topic_set['scores'] for metric, score in group.items()}
            definitions = topic_set['metric_definitions']
            eval_key = topic_set['eval_key']

            scores[display][name] = expected
            commands[display][name] = format_run_command(command)
            quoted_runfile = quote(runfile)
            eval_commands[display][name] = '\n\n'.join(
                'python -m pyserini.eval.trec_eval \\\n'
                f'  {definitions[metric]} {eval_key} \\\n'
                f'  {quoted_runfile}'
                for metric in expected)

    clip, blip = REPORT_CONDITIONS
    rows = []
    for row_cnt, display in enumerate(scores, start=1):
        cells = [f'{scores[display][name][metric]:.4f}' for name in REPORT_CONDITIONS for metric in REPORT_METRICS]
        rows.append(Template(row_template).substitute(
            {f's{i}': cell for i, cell in enumerate(cells, start=1)},
            row_cnt=row_cnt,
            dataset=display,
            cmd1=commands[display][clip],
            cmd2=commands[display][blip],
            eval_cmd1=eval_commands[display][clip],
            eval_cmd2=eval_commands[display][blip]))

    with open(args.output, 'w') as out:
        out.write(Template(html_template).substitute(title='Pyserini: M-BEIR', rows='\n'.join(rows)))


def main():
    parser = argparse.ArgumentParser(description='Run reproductions for M-BEIR.')
    parser.add_argument('--generate-report', action='store_true', help='Generate report.')
    parser.add_argument('--output', help='File to store report.')
    parser.add_argument('--list-conditions', action='store_true', help='List available conditions.')
    parser.add_argument('--all', action='store_true', help='Run all conditions.')
    parser.add_argument('--condition', help='Run both union and local retrieval for this condition.')
    parser.add_argument('--directory', default='', help='Base directory for run files.')
    parser.add_argument('--dry-run', action='store_true', help='Show expected scores without executing retrieval or evaluation.')
    parser.add_argument('--print-commands', action='store_true', help='Print retrieval and evaluation commands.')
    args = parser.parse_args()

    if args.generate_report:
        if not args.output:
            parser.error('Must specify report filename with --output.')
        generate_report(args)
        return

    condition_names = get_condition_names('mbeir.yaml')
    if args.list_conditions:
        print('\n'.join(condition_names))
        return

    if not args.all and not args.condition:
        parser.error('Must specify --condition or --all.')
    if args.condition and args.condition not in condition_names:
        parser.error(f'Unknown condition: {args.condition}')
    if args.all and args.condition:
        parser.error('Specify either --all or --condition.')

    run_conditions('mbeir', get_run_command,
                   condition=args.condition, directory=args.directory,
                   dry_run=args.dry_run, print_commands=args.print_commands)


if __name__ == '__main__':
    main()
