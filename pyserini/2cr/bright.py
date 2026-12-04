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
import importlib.resources
import os
import sys
from collections import defaultdict
from shlex import quote
from string import Template

import yaml

from ._base import (
    format_eval_command,
    format_run_command,
    get_condition_names,
    read_file,
    run_conditions,
)

# Dataset order for the HTML report.
bright_keys = ['biology', 
             'earth-science', 
             'economics', 
             'psychology', 
             'robotics', 
             'stackoverflow', 
             'sustainable-living', 
             'pony', 
             'leetcode', 
             'aops', 
             'theoremqa-theorems', 
             'theoremqa-questions'
             ]

models = ['bm25', 
          'bm25qs', 
          'splade-v3', 
          'bge-large-en-v1.5.flat',
          'diver-retriever-4b',
          'reason-embed-qwen3-4b-0928']


def list_datasets():
    for dataset in bright_keys:
        print(dataset)


def generate_report(args):
    table = defaultdict(lambda: defaultdict(lambda: defaultdict(lambda: 0.0)))
    commands = defaultdict(lambda: defaultdict(lambda: ''))
    eval_commands = defaultdict(lambda: defaultdict(lambda: ''))

    html_template = read_file('bright_html.template')
    row_template = read_file('bright_html_row.template')

    with importlib.resources.files('pyserini.2cr').joinpath('bright.yaml').open('r') as f:
        yaml_data = yaml.safe_load(f)
        for condition in yaml_data['conditions']:
            name = condition['name']

            for topic_set in condition['topics']:
                dataset = topic_set['dataset']
                runfile, cmd = get_run_command('bright', condition, topic_set, args.directory)
                commands[dataset][name] = format_run_command(cmd)

                for expected in topic_set['scores']:
                    for metric in expected:
                        eval_cmd = f'python -m pyserini.eval.trec_eval {topic_set['metric_definitions'][metric]} {topic_set['eval_key']} {quote(runfile)}'
                        eval_commands[dataset][name] += format_eval_command(eval_cmd) + '\n\n'
                        
                        table[dataset][name][metric] = expected[metric]

        row_cnt = 1
        main_rows = []
        
        for dataset in bright_keys:
            s = Template(row_template)
            s = s.substitute(row_cnt=row_cnt,
                             dataset=dataset,
                             s1=f'{table[dataset]["bm25"]["nDCG@10"]:8.3f}',
                             s2=f'{table[dataset]["bm25"]["R@100"]:8.3f}',
                             s3=f'{table[dataset]["bm25qs"]["nDCG@10"]:8.3f}',
                             s4=f'{table[dataset]["bm25qs"]["R@100"]:8.3f}',
                             s5=f'{table[dataset]["splade-v3"]["nDCG@10"]:8.3f}',
                             s6=f'{table[dataset]["splade-v3"]["R@100"]:8.3f}',
                             s7=f'{table[dataset]["bge-large-en-v1.5.flat"]["nDCG@10"]:8.3f}',
                             s8=f'{table[dataset]["bge-large-en-v1.5.flat"]["R@100"]:8.3f}',
                             s9=f'{table[dataset]["diver-retriever-4b"]["nDCG@10"]:8.3f}',
                             s10=f'{table[dataset]["diver-retriever-4b"]["R@100"]:8.3f}',
                             s11=f'{table[dataset]["reason-embed-qwen3-4b-0928"]["nDCG@10"]:8.3f}',
                             s12=f'{table[dataset]["reason-embed-qwen3-4b-0928"]["R@100"]:8.3f}',
                             cmd1=commands[dataset]["bm25"],
                             cmd2=commands[dataset]["bm25qs"],
                             cmd3=commands[dataset]["splade-v3"],
                             cmd4=commands[dataset]["bge-large-en-v1.5.flat"],
                             cmd5=commands[dataset]["diver-retriever-4b"],
                             cmd6=commands[dataset]["reason-embed-qwen3-4b-0928"],
                             eval_cmd1=eval_commands[dataset]["bm25"].rstrip(),
                             eval_cmd2=eval_commands[dataset]["bm25qs"].rstrip(),
                             eval_cmd3=eval_commands[dataset]["splade-v3"].rstrip(),
                             eval_cmd4=eval_commands[dataset]["bge-large-en-v1.5.flat"].rstrip(),
                             eval_cmd5=eval_commands[dataset]["diver-retriever-4b"].rstrip(),
                             eval_cmd6=eval_commands[dataset]["reason-embed-qwen3-4b-0928"].rstrip())
            main_rows.append(s)
            row_cnt += 1
            
        main_rows = '\n'.join(main_rows)
        with open(args.output, 'w') as out:
            out.write(Template(html_template).substitute(title='Pyserini: BRIGHT', main_rows=main_rows))


def get_run_command(collection, condition, topic_set, directory=''):
    dataset = topic_set['dataset']
    runfile = os.path.join(directory, f'run.{collection}.{condition["name"]}.{dataset}.txt')
    command = Template(condition['command']).substitute(
        dataset=dataset, topics=quote(topic_set['topic_key']), output=quote(runfile),
        query_prefix=topic_set.get('query_prefix', ''))
    return runfile, command


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Generate regression matrix for BRIGHT corpora.')
    # To list all conditions/datasets
    parser.add_argument('--list-conditions', action='store_true', default=False, help='List available conditions.')
    parser.add_argument('--list-datasets', action='store_true', default=False, help='List available datasets.')
    # For generating reports
    parser.add_argument('--generate-report', action='store_true', default=False, help='Generate report.')
    parser.add_argument('--output', type=str, help='File to store report.', required=False)
    # For actually running the experimental conditions
    parser.add_argument('--all', action='store_true', default=False, help='Run all conditions.')
    parser.add_argument('--condition', type=str, help='Condition to run.', required=False)
    parser.add_argument('--dataset', type=str, help='Dataset to run.', required=False)
    parser.add_argument('--directory', type=str, help='Base directory.', default='', required=False)
    parser.add_argument('--dry-run', action='store_true', default=False, help='Show expected scores without executing retrieval or evaluation.')
    parser.add_argument('--skip-eval', action='store_true', default=False, help='Skip running trec_eval.')
    parser.add_argument('--print-commands', action='store_true', default=False, help='Print retrieval and evaluation commands.')
    args = parser.parse_args()
    condition_names = get_condition_names('bright.yaml')

    if args.list_conditions:
        print('\n'.join(condition_names))
        sys.exit()
    
    if args.list_datasets:
        list_datasets()
        sys.exit()

    if args.generate_report:
        if not args.output:
            print('Must specify report filename with --output.')
            sys.exit()

        generate_report(args)
        sys.exit()

    if args.dataset and args.dataset not in bright_keys:
        parser.error(f'Unknown dataset: {args.dataset}')

    if args.condition and args.condition not in condition_names:
        print(f'Invalid condition: {args.condition}')
        sys.exit()

    if not args.all and not args.condition:
        print('Must specify a specific condition using --condition or use --all to run all conditions.')
        sys.exit()
        
    if args.all and (args.condition or args.dataset):
        print('Specifying --all will run all conditions and datasets')
        sys.exit()

    run_conditions(
        'bright', get_run_command, format_run_command,
        condition=args.condition, all_conditions=args.all, dataset=args.dataset,
        directory=args.directory, dry_run=args.dry_run, skip_eval=args.skip_eval,
        print_commands=args.print_commands)
