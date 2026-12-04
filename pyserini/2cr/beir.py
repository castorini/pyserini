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
from statistics import mean
from string import Template

import yaml

from ._base import (
    format_eval_command,
    format_run_command,
    get_condition_names,
    read_file,
    run_conditions,
)

dense_threads = 16
dense_batch_size = 512
sparse_threads = 16
sparse_batch_size = 128

metrics = ['nDCG@10', 'R@100', 'R@1000']

# Dataset order for the HTML report.
beir_keys = ['trec-covid',
             'bioasq',
             'nfcorpus',
             'nq',
             'hotpotqa',
             'fiqa',
             'signal1m',
             'trec-news',
             'robust04',
             'arguana',
             'webis-touche2020',
             'cqadupstack-android',
             'cqadupstack-english',
             'cqadupstack-gaming',
             'cqadupstack-gis',
             'cqadupstack-mathematica',
             'cqadupstack-physics',
             'cqadupstack-programmers',
             'cqadupstack-stats',
             'cqadupstack-tex',
             'cqadupstack-unix',
             'cqadupstack-webmasters',
             'cqadupstack-wordpress',
             'quora',
             'dbpedia-entity',
             'scidocs',
             'fever',
             'climate-fever',
             'scifact'
             ]

models = ['bm25-flat', 
          'bm25-multifield', 
          'splade-pp-ed',
          'splade-v3',
          'splade-v3-onnx',
          'contriever', 
          'contriever-msmarco', 
          'bge-base-en-v1.5.faiss',
          'bge-base-en-v1.5.lucene-flat',
          'slideon-pytorch',
          'slideon-onnx']


def list_datasets():
    for dataset in beir_keys:
        print(dataset)


def generate_report(args):
    table = defaultdict(lambda: defaultdict(lambda: defaultdict(lambda: 0.0)))
    commands = defaultdict(lambda: defaultdict(lambda: ''))
    eval_commands = defaultdict(lambda: defaultdict(lambda: ''))
    cqa_commands = defaultdict(lambda: '')
    cqa_eval_commands = defaultdict(lambda: '')

    html_template = read_file('beir_html.template')
    row_template = read_file('beir_html_row.template')

    with importlib.resources.files('pyserini.2cr').joinpath('beir.yaml').open('r') as f:
        yaml_data = yaml.safe_load(f)
        for condition in yaml_data['conditions']:
            name = condition['name']

            for topic_set in condition['topics']:
                dataset = topic_set['dataset']
                runfile, cmd = get_run_command('beir', condition, topic_set, args.directory)
                commands[dataset][name] = format_run_command(cmd)

                if dataset.startswith('cqadupstack-'):
                    cqa_commands[name] += commands[dataset][name] + '\n\n'

                for expected in topic_set['scores']:
                    for metric in expected:
                        eval_cmd = f'python -m pyserini.eval.trec_eval {topic_set['metric_definitions'][metric]} {topic_set['eval_key']} {quote(runfile)}'
                        eval_commands[dataset][name] += format_eval_command(eval_cmd) + '\n\n'
                        
                        if dataset.startswith('cqadupstack-'):
                            cqa_eval_commands[name] += eval_commands[dataset][name]
                        
                        table[dataset][name][metric] = expected[metric]

        row_cnt = 1
        main_rows = []
        cqa_rows = []
        cqa_row_flag = False
        cqadupstack_sums = defaultdict(lambda: defaultdict(float))
        
        for dataset in beir_keys:
            s = Template(row_template)
            s = s.substitute(row_cnt=row_cnt,
                             dataset=dataset.split('-')[1] if dataset.startswith('cqadupstack-') else dataset,
                             s1=f'{table[dataset]["bm25-flat"]["nDCG@10"]:8.3f}',
                             s2=f'{table[dataset]["bm25-flat"]["R@100"]:8.3f}',
                             s3=f'{table[dataset]["bm25-multifield"]["nDCG@10"]:8.3f}',
                             s4=f'{table[dataset]["bm25-multifield"]["R@100"]:8.3f}',
                             s5=f'{table[dataset]["splade-v3"]["nDCG@10"]:8.3f}',
                             s6=f'{table[dataset]["splade-v3"]["R@100"]:8.3f}',
                             s7=f'{table[dataset]["slideon-pytorch"]["nDCG@10"]:8.3f}',
                             s8=f'{table[dataset]["slideon-pytorch"]["R@100"]:8.3f}',
                             s9=f'{table[dataset]["bge-base-en-v1.5.faiss"]["nDCG@10"]:8.3f}',
                             s10=f'{table[dataset]["bge-base-en-v1.5.faiss"]["R@100"]:8.3f}',

                             cmd1=commands[dataset]["bm25-flat"],
                             cmd2=commands[dataset]["bm25-multifield"],
                             cmd3=commands[dataset]["splade-v3"],
                             cmd4=commands[dataset]["slideon-pytorch"],
                             cmd5=commands[dataset]["bge-base-en-v1.5.faiss"],

                             eval_cmd1=eval_commands[dataset]["bm25-flat"].rstrip(),
                             eval_cmd2=eval_commands[dataset]["bm25-multifield"].rstrip(),
                             eval_cmd3=eval_commands[dataset]["splade-v3"].rstrip(),
                             eval_cmd4=eval_commands[dataset]["slideon-pytorch"].rstrip(),
                             eval_cmd5=eval_commands[dataset]["bge-base-en-v1.5.faiss"].rstrip())
            row_cnt += 1
            if dataset.startswith('cqadupstack-'):
                cqa_rows.append(s)
                if cqa_row_flag is False:
                    cqa_row_flag = True

                for model in models:
                    for metric in metrics:
                        cqadupstack_sums[model][metric] += table[dataset][model][metric]
            else:
                if cqa_row_flag:
                    cqa_row_flag = False
                    cqa_row = Template(row_template)
                    cqa_row = cqa_row.substitute(row_cnt=row_cnt,
                             dataset='cqadupstack (average)',
                             s1=f'{cqadupstack_sums["bm25-flat"]["nDCG@10"]/12:8.3f}',
                             s2=f'{cqadupstack_sums["bm25-flat"]["R@100"]/12:8.3f}',
                             s3=f'{cqadupstack_sums["bm25-multifield"]["nDCG@10"]/12:8.3f}',
                             s4=f'{cqadupstack_sums["bm25-multifield"]["R@100"]/12:8.3f}',
                             s5=f'{cqadupstack_sums["splade-v3"]["nDCG@10"]/12:8.3f}',
                             s6=f'{cqadupstack_sums["splade-v3"]["R@100"]/12:8.3f}',
                             s7=f'{cqadupstack_sums["slideon-pytorch"]["nDCG@10"]/12:8.3f}',
                             s8=f'{cqadupstack_sums["slideon-pytorch"]["R@100"]/12:8.3f}',
                             s9=f'{cqadupstack_sums["bge-base-en-v1.5.faiss"]["nDCG@10"]/12:8.3f}',
                             s10=f'{cqadupstack_sums["bge-base-en-v1.5.faiss"]["R@100"]/12:8.3f}',

                             cmd1=cqa_commands["bm25-flat"],
                             cmd2=cqa_commands["bm25-multifield"],
                             cmd3=cqa_commands["splade-v3"],
                             cmd4=cqa_commands["slideon-pytorch"],
                             cmd5=cqa_commands["bge-base-en-v1.5.faiss"],

                             eval_cmd1=cqa_eval_commands["bm25-flat"].rstrip(),
                             eval_cmd2=cqa_eval_commands["bm25-multifield"].rstrip(),
                             eval_cmd3=cqa_eval_commands["splade-v3"].rstrip(),
                             eval_cmd4=cqa_eval_commands["slideon-pytorch"].rstrip(),
                             eval_cmd5=cqa_eval_commands["bge-base-en-v1.5.faiss"].rstrip())
                    main_rows.append(cqa_row)
                    row_cnt += 1
                main_rows.append(s)
            
        # Match the main table's dataset weighting: CQADupStack contributes once,
        # using its subset mean. Average reference scores before display rounding.
        main_datasets = [dataset for dataset in beir_keys if not dataset.startswith('cqadupstack-')]
        cqa_datasets = [dataset for dataset in beir_keys if dataset.startswith('cqadupstack-')]
        report_models = ['bm25-flat', 'bm25-multifield', 'splade-v3', 'slideon-pytorch', 'bge-base-en-v1.5.faiss']
        averages = {}
        cqa_averages = {}
        for i, model in enumerate(report_models):
            for j, metric in enumerate(('nDCG@10', 'R@100'), start=1):
                scores = [table[dataset][model][metric] for dataset in main_datasets]
                cqa_average = mean(table[dataset][model][metric] for dataset in cqa_datasets)
                scores.append(cqa_average)
                averages[f's{2 * i + j}'] = f'{mean(scores):.3f}'
                cqa_averages[f's{2 * i + j}'] = f'{cqa_average:.3f}'
        avg_template = Template(read_file('beir_html_avg_row.template'))
        avg_row = avg_template.substitute(averages)
        cqa_avg_row = avg_template.substitute(cqa_averages)

        main_rows = '\n'.join(main_rows)
        cqa_rows = '\n'.join(cqa_rows)
        with open(args.output, 'w') as out:
            out.write(Template(html_template).substitute(
                title='Pyserini: BEIR', main_rows=main_rows, cqa_rows=cqa_rows, avg_row=avg_row, cqa_avg_row=cqa_avg_row))


def get_run_command(collection, condition, topic_set, directory=''):
    dataset = topic_set['dataset']
    runfile = os.path.join(directory, f'run.{collection}.{condition["name"]}.{dataset}.txt')
    command = Template(condition['command']).substitute(
        dataset=dataset, topics=quote(topic_set['topic_key']), output=quote(runfile),
        sparse_threads=sparse_threads, sparse_batch_size=sparse_batch_size,
        dense_threads=dense_threads, dense_batch_size=dense_batch_size,
        query_prefix=topic_set.get('query_prefix', '""'))
    return runfile, command


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Generate regression matrix for BeIR corpora.')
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
    condition_names = get_condition_names('beir.yaml')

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
        'beir', get_run_command, format_run_command,
        condition=args.condition, all_conditions=args.all, dataset=args.dataset,
        directory=args.directory, dry_run=args.dry_run, skip_eval=args.skip_eval,
        print_commands=args.print_commands)
