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
    ['ar', 'arabic'],
    ['bn', 'bengali'],
    ['en', 'english'],
    ['es', 'spanish'],
    ['fa', 'persian'],
    ['fi', 'finnish'],
    ['fr', 'french'],
    ['hi', 'hindi'],
    ['id', 'indonesian'],
    ['ja', 'japanese'],
    ['ko', 'korean'],
    ['ru', 'russian'],
    ['sw', 'swahili'],
    ['te', 'telugu'],
    ['th', 'thai'],
    ['zh', 'chinese'],
    ['de', 'german'],
    ['yo', 'yoruba']
]

report_models = [
    {
        'name': 'bm25',
        'label': 'BM25',
        'description': 'BM25',
    },
    {
        'name': 'mdpr-tied-pft-msmarco',
        'label': 'mDPR\u00a0pFT',
        'description': 'mDPR (tied encoders), pre-FT w/ MS MARCO',
    },
    {
        'name': 'bm25-mdpr-tied-pft-msmarco-hybrid',
        'label': 'BM25+mDPR\u00a0pFT',
        'description': 'hybrid of BM25 and mDPR (tied encoders), pre-FT w/ MS MARCO',
    },
    {
        'name': 'mdpr-tied-pft-msmarco-ft-all',
        'label': 'mDPR\u00a0pFT+FT1',
        'description': 'mDPR (tied encoders), pre-FT w/ MS MARCO then FT w/ all Mr. TyDi',
    },
    {
        'name': 'mdpr-tied-pft-msmarco-ft-miracl',
        'label': 'mDPR\u00a0pFT+FT2',
        'description': 'mDPR (tied encoders), pre-FT w/ MS MARCO then in-lang FT w/ MIRACL',
    },
    {
        'name': 'mcontriever-tied-pft-msmarco',
        'label': 'mContriever',
        'description': 'mContriever (tied encoders), pre-FT w/ MS MARCO',
    },
]


def generate_table_rows(table, row_template, commands, eval_commands, topic_headers, table_id, split, metric):
    row_cnt = 1
    html_rows = []
    command_template = Template(read_file('html_commands.template'))

    for model in report_models:
        s = Template(row_template)

        keys = {}
        used_langs = 0
        for lang in languages:
            keys[lang[0]] = f'{model["name"]}.{lang[0]}'
            used_langs += 1 if table[keys[lang[0]]][split][metric] != 0 else 0

        sum = table[keys["ar"]][split][metric] + \
              table[keys["bn"]][split][metric] + \
              table[keys["en"]][split][metric] + \
              table[keys["es"]][split][metric] + \
              table[keys["fa"]][split][metric] + \
              table[keys["fi"]][split][metric] + \
              table[keys["fr"]][split][metric] + \
              table[keys["hi"]][split][metric] + \
              table[keys["id"]][split][metric] + \
              table[keys["ja"]][split][metric] + \
              table[keys["ko"]][split][metric] + \
              table[keys["ru"]][split][metric] + \
              table[keys["sw"]][split][metric] + \
              table[keys["te"]][split][metric] + \
              table[keys["th"]][split][metric] + \
              table[keys["zh"]][split][metric] + \
              table[keys["de"]][split][metric] + \
              table[keys["yo"]][split][metric]
        avg = sum / used_langs

        panels = {}
        for i, (lang, _) in enumerate(languages, 1):
            key = keys[lang]
            topics, qrels = topic_headers[key]
            panels[f'panel{i}'] = command_template.substitute(
                tab_id=f'table{table_id}-row{row_cnt}-tab{i}', active=' show active' if i == 1 else '',
                topics=escape(topics), qrels=escape(qrels), command=escape(commands[key]),
                eval_commands=escape(eval_commands[key][metric]))
        s = s.substitute(**panels, table_cnt=table_id,
                         row_cnt=row_cnt,
                         model=escape(model['label']),
                         ar=f'{table[keys["ar"]][split][metric]:.3f}',
                         bn=f'{table[keys["bn"]][split][metric]:.3f}',
                         en=f'{table[keys["en"]][split][metric]:.3f}',
                         es=f'{table[keys["es"]][split][metric]:.3f}',
                         fa=f'{table[keys["fa"]][split][metric]:.3f}',
                         fi=f'{table[keys["fi"]][split][metric]:.3f}',
                         fr=f'{table[keys["fr"]][split][metric]:.3f}',
                         hi=f'{table[keys["hi"]][split][metric]:.3f}',
                         id=f'{table[keys["id"]][split][metric]:.3f}',
                         ja=f'{table[keys["ja"]][split][metric]:.3f}',
                         ko=f'{table[keys["ko"]][split][metric]:.3f}',
                         ru=f'{table[keys["ru"]][split][metric]:.3f}',
                         sw=f'{table[keys["sw"]][split][metric]:.3f}',
                         te=f'{table[keys["te"]][split][metric]:.3f}',
                         th=f'{table[keys["th"]][split][metric]:.3f}',
                         zh=f'{table[keys["zh"]][split][metric]:.3f}',
                         de=f'{table[keys["de"]][split][metric]:.3f}',
                         yo=f'{table[keys["yo"]][split][metric]:.3f}',
                         avg=f'{avg:.3f}')

        s = s.replace("0.000", "--")
        html_rows.append(s)
        row_cnt += 1

    return html_rows


def generate_report(args):
    table = defaultdict(lambda: defaultdict(lambda: defaultdict(lambda: 0.0)))
    topic_headers = defaultdict(lambda: ('', ''))
    commands = defaultdict(lambda: '')
    eval_commands = defaultdict(lambda: defaultdict(lambda: ''))

    html_template = read_file('miracl_html.template')
    table_template = read_file('miracl_html_table.template')
    row_template = read_file('miracl_html_table_row.template')

    with importlib.resources.files('pyserini.2cr').joinpath('miracl.yaml').open('r') as f:
        yaml_data = yaml.safe_load(f)
        for condition in yaml_data['conditions']:
            name = condition['name']
            for topic_set in condition['topics']:
                split = topic_set['split']
                runfile, cmd = get_run_command('miracl', condition, topic_set, args.directory)
                if split == 'dev':
                    topic_headers[name] = (topic_set["topic_key"], topic_set["eval_key"])
                    commands[name] = format_run_command(cmd)
                for expected in topic_set['scores']:
                    for metric, score in expected.items():
                        # Preserve the report's existing three-decimal rounding.
                        table[name][split][metric] = score + (1e-5 if str(score).endswith('5') else 0)
                        if split == 'dev':
                            definitions = topic_set['metric_definitions'][metric]
                            eval_cmd = f'python -m pyserini.eval.trec_eval {definitions} {topic_set["eval_key"]} {quote(runfile)}'
                            eval_commands[name][metric] = eval_cmd

        tables_html = []

        split = 'dev'

        # Build the table for MRR@100, test queries
        html_rows = generate_table_rows(table, row_template, commands, eval_commands, topic_headers, 1, split, 'nDCG@10')
        all_rows = '\n'.join(html_rows)
        tables_html.append(Template(table_template).substitute(desc=f'nDCG@10, {split}&nbsp;queries', rows=all_rows))

        # Build the table for R@100, test queries
        html_rows = generate_table_rows(table, row_template, commands, eval_commands, topic_headers, 2, split, 'R@100')
        all_rows = '\n'.join(html_rows)
        tables_html.append(Template(table_template).substitute(desc=f'Recall@100, {split}&nbsp;queries', rows=all_rows))

    key = '\n'.join(
        f'  <li>{escape(model["label"])}: {escape(model["description"])}</li>'
        for model in report_models)
    programmatic_execution = Template(read_file('programmatic_execution.template')).substitute(
        corpus='miracl', example_condition='bm25.ar', output='docs/2cr/miracl.html')
    with open(args.output, 'w') as out:
        out.write(Template(html_template).substitute(title='Pyserini: MIRACL', corpus='miracl', key=key, tables=' '.join(tables_html),
            programmatic_execution=programmatic_execution))


def get_run_command(collection, condition, topic_set, directory=''):
    split = topic_set['split']
    runfile = os.path.join(directory, f'run.{collection}.{condition["name"]}.{split}.txt')
    values = {'topics': quote(topic_set['topic_key']), 'output': quote(runfile)}

    if 'hybrid' in condition['name']:
        lang = condition['language']
        bm25 = f'run.miracl.bm25.{lang}.{split}.txt'
        mdpr = f'run.miracl.mdpr-tied-pft-msmarco.{lang}.{split}.txt'
        values['bm25_output'] = quote(os.path.join(directory, bm25))
        values['mdpr_output'] = quote(os.path.join(directory, mdpr))

    return runfile, Template(condition['command']).substitute(RETRIEVAL_DEFAULTS, **values)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Run reproductions for MIRACL.')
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

    condition_names = get_condition_names('miracl.yaml')

    if args.list_conditions:
        print('\n'.join(condition_names))
        sys.exit()

    if not args.all and not args.condition:
        parser.error('Must specify --condition or --all.')

    if args.condition and args.condition not in condition_names:
        parser.error(f'Unknown condition: {args.condition}')

    if args.all and args.condition:
        parser.error('Specify either --all or --condition.')

    run_conditions('miracl', get_run_command,
                   condition=args.condition, directory=args.directory,
                   dry_run=args.dry_run, print_commands=args.print_commands)
