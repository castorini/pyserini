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
from html import escape
from shlex import quote
from string import Template

import yaml

from ._base import (
    RETRIEVAL_DEFAULTS,
    format_run_command,
    get_condition_names,
    read_file,
    run_conditions,
)

languages = [
    ['ha', 'hausa'],
    ['so', 'somali'],
    ['sw', 'swahili'],
    ['yo', 'yoruba']
]

splits = [
    {'name': 'test-a', 'label': 'Test Set A'},
    {'name': 'test-a-pools', 'label': 'Test Set A (Pools)'},
    {'name': 'test-b', 'label': 'Test Set B'},
]

report_models = [
    {
        'name': 'bm25-qt',
        'label': 'BM25 Human QT',
        'description': 'BM25 human query translation',
    },
    {
        'name': 'bm25-dt',
        'label': 'BM25 Machine DT',
        'description': 'BM25 machine document translation',
    },
    {
        'name': 'mdpr-tied-pft-msmarco',
        'label': 'mDPR pFT',
        'description': 'mDPR (tied encoders), pre-FT w/ MS MARCO',
    },
    {
        'name': 'afriberta-pft-msmarco-ft-mrtydi',
        'label': 'AfriBERTa-DPR',
        'description': 'AfriBERTa, pre-FT w/ MS MARCO FT w/ latin Mr. TyDi',
    },
    {
        'name': 'bm25-dt-afriberta-dpr-fusion',
        'label': 'RRF (BM25 DT + AfriBERTa-DPR)',
        'description': 'RRF Fusion of BM25 Machine DT and AfriBERTa-DPR',
    },
]


def generate_table_rows(table, row_template, commands, eval_commands, topic_headers, table_id, split):
    html_rows = []
    command_template = Template(read_file('html_commands.template'))
    metrics = ('nDCG@20', 'R@100')
    for row_cnt, model in enumerate(report_models, 1):
        values = {'table_cnt': table_id, 'row_cnt': row_cnt, 'model': escape(model['label'])}
        score_cells = []
        scores = {metric: [] for metric in metrics}
        for i, (lang, _) in enumerate(languages, 1):
            key = f'{model["name"]}.{lang}'
            for metric in metrics:
                score = table[key][split][metric]
                scores[metric].append(score)
                score_cells.append(f'<td>{score:.4f}</td>' if score else '<td>--</td>')
            topics, qrels = topic_headers[key]
            values[f'panel{i}'] = command_template.substitute(
                tab_id=f'table{table_id}-row{row_cnt}-tab{i}', active=' show active' if i == 1 else '',
                topics=escape(topics), qrels=escape(qrels), command=escape(commands[key]),
                eval_commands=escape('\n'.join(eval_commands[key][metric] for metric in metrics)))
        score_cells.append('<td></td>')
        for metric in metrics:
            used = [score for score in scores[metric] if score != 0]
            avg = sum(used) / len(used) if used else 0
            score_cells.append(f'<td>{avg:.4f}</td>' if avg else '<td>--</td>')
        values['score_cells'] = '\n'.join(score_cells)
        html_rows.append(Template(row_template).substitute(values))
    return html_rows


def generate_report(args):
    table = defaultdict(lambda: defaultdict(lambda: defaultdict(lambda: 0.0)))
    topic_headers = defaultdict(lambda: ('', ''))
    commands = defaultdict(lambda: '')
    eval_commands = defaultdict(lambda: defaultdict(lambda: ''))

    html_template = read_file('ciral_html.template')
    table_template = read_file('ciral_html_table.template')
    row_template = read_file('ciral_html_table_row.template')

    with importlib.resources.files('pyserini.2cr').joinpath('ciral.yaml').open('r') as f:
        yaml_data = yaml.safe_load(f)

    tables_html = []
    for split_info in splits:
        split = split_info['name']
        for condition in yaml_data['conditions']:
            name = condition['name']
            for topic_set in condition['topics']:
                if topic_set['split'] != split:
                    continue
                runfile, cmd = get_run_command('ciral', condition, topic_set, args.directory)
                topic_headers[name] = (topic_set["topic_key"], topic_set["eval_key"])
                commands[name] = format_run_command(cmd)
                for scores in topic_set['scores']:
                    for metric, score in scores.items():
                        table[name][split][metric] = score
                        definitions = topic_set['metric_definitions'][metric]
                        eval_cmd = f'python -m pyserini.eval.trec_eval {definitions} {topic_set["eval_key"]} {quote(runfile)}'
                        eval_commands[name][metric] = eval_cmd

        html_rows = generate_table_rows(
            table, row_template, commands, eval_commands, topic_headers, len(tables_html) + 1, split)
        tables_html.append(Template(table_template).substitute(desc=split_info['label'], rows='\n'.join(html_rows)))

    key = '\n'.join(
        f'  <li>{escape(model["label"])}: {escape(model["description"])}</li>'
        for model in report_models)
    programmatic_execution = Template(read_file('programmatic_execution.template')).substitute(
        corpus='ciral', example_condition='bm25-qt.ha', output='docs/2cr/ciral.html')
    with open(args.output, 'w') as out:
        out.write(Template(html_template).substitute(
            title='Pyserini: CIRAL', corpus='ciral', key=key, tables=' '.join(tables_html),
            programmatic_execution=programmatic_execution))


def get_run_command(collection, condition, topic_set, directory=''):
    split = topic_set['split']
    runfile = os.path.join(directory, f'run.{collection}.{condition["name"]}.{split}.txt')
    values = {'topics': quote(topic_set['topic_key']),
              'output': quote(runfile),
              'fusion_tag': 'rrf-afridpr-bmdt'}

    if 'fusion' in condition['name']:
        lang = condition['language']
        bm25 = f'run.ciral.bm25-dt.{lang}.{split}.txt'
        dpr = f'run.ciral.afriberta-pft-msmarco-ft-mrtydi.{lang}.{split}.txt'
        values['bm25_dt_output'] = quote(os.path.join(directory, bm25))
        values['afriberta_dpr_output'] = quote(os.path.join(directory, dpr))

    return runfile, Template(condition['command']).substitute(RETRIEVAL_DEFAULTS, **values)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Run reproductions for CIRAL.')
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

    condition_names = get_condition_names('ciral.yaml')

    if args.list_conditions:
        print('\n'.join(condition_names))
        sys.exit()

    if not args.all and not args.condition:
        parser.error('Must specify --condition or --all.')

    if args.condition and args.condition not in condition_names:
        parser.error(f'Unknown condition: {args.condition}')

    if args.all and args.condition:
        parser.error('Specify either --all or --condition.')

    run_conditions('ciral', get_run_command,
                   condition=args.condition, directory=args.directory,
                   dry_run=args.dry_run, print_commands=args.print_commands)
