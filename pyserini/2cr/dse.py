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
    format_run_command,
    get_condition_names,
    get_eval_command as get_shared_eval_command,
    read_file,
    run_conditions,
)


def generate_report(args):
    html_template = read_file('dse_html.template')
    row_template = read_file('dse_html_row.template')
    config = yaml.safe_load(read_file('dse.yaml'))

    # Wiki-SS and SlideVQA report different metrics, so each gets its own table.
    rows = defaultdict(list)
    topic_sets = [(condition, topic_set) for condition in config['conditions'] for topic_set in condition['topics']]
    for row_cnt, (condition, topic_set) in enumerate(topic_sets, start=1):
        runfile, cmd = get_run_command('dse', condition, topic_set, args.directory)
        expected = topic_set['scores'][0]
        rows[topic_set['dataset']].append(Template(row_template).substitute(
            row_cnt=row_cnt,
            dataset=topic_set['dataset'],
            score_cells=''.join(f'<td>{score:.4f}</td>\n' for score in expected.values()),
            detail_colspan=1 + len(expected),
            cmd=format_run_command(cmd),
            eval_cmd='\n'.join(get_eval_command(topic_set, metric, runfile) for metric in expected)))

    with open(args.output, 'w') as out:
        out.write(Template(html_template).substitute(title='Pyserini: DSE',
                                                     wiki_rows='\n'.join(rows['wiki-ss-nq']),
                                                     slide_rows='\n'.join(rows['slidevqa'])))


def get_run_command(collection, condition, topic_set, directory=''):
    runfile = os.path.join(directory, f'run.{collection}.{condition["name"]}.{topic_set["dataset"]}.txt')
    command = Template(condition['command']).substitute(
        index=topic_set['index'],
        topics=quote(topic_set['topic_key']),
        output=quote(runfile))

    return runfile, command


def get_eval_command(topic_set, metric, runfile):
    # Wiki-SS-NQ has no qrels: accuracy is answer matching against the retrieved screenshots' text.
    if topic_set['dataset'] != 'wiki-ss-nq':
        return get_shared_eval_command(topic_set, metric, runfile)
    return f'python -m pyserini.eval.evaluate_wiki_ss_run --run-file {quote(runfile)} {topic_set["metric_definitions"][metric]}'


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Run reproductions for DSE.')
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

    condition_names = get_condition_names('dse.yaml')

    if args.list_conditions:
        print('\n'.join(condition_names))
        sys.exit()

    if not args.all and not args.condition:
        parser.error('Must specify --condition or --all.')

    if args.condition and args.condition not in condition_names:
        parser.error(f'Unknown condition: {args.condition}')

    if args.all and args.condition:
        parser.error('Specify either --all or --condition.')

    run_conditions('dse', get_run_command,
                   condition=args.condition, directory=args.directory,
                   dry_run=args.dry_run, print_commands=args.print_commands,
                   get_eval_command=get_eval_command)
