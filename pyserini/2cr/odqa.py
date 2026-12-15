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
from html import escape
from shlex import join, split
from string import Template

import yaml

from ._base import (
    RETRIEVAL_DEFAULTS,
    get_eval_command,
    read_file,
    run_conditions,
)

# The models: the rows of the results table will be ordered this way.
models = [
    'BM25-k1_0.9_b_0.4',
    'BM25-k1_0.9_b_0.4_dpr-topics',
    'GarT5-RRF',
    'DPR',
    'DPR-DKRR',
    'DPR-Hybrid',
    'GarT5RRF-DKRR-RRF'
]


def format_command(raw):
    args = split(raw)
    lines = [join(args[:3])]
    hybrid = args[2] == 'pyserini.search.hybrid'
    for arg in args[3:]:
        subcommand = hybrid and arg in {'dense', 'sparse', 'fusion', 'run'}
        if arg.startswith('--') or subcommand:
            indent = '    ' if hybrid and not subcommand else '  '
            lines.append(indent + join([arg]))
        else:
            lines[-1] += ' ' + join([arg])
    return ' \\\n'.join(lines)


def list_conditions():
    for model in models:
        print(model)


def get_run_command(collection, entry, topic_set, directory):
    name = entry['name']
    topics = topic_set['topic_key']
    hits = 1000
    prefix = os.path.join(directory, f'run.odqa.{name}.{topics}')
    runfile = prefix + ('.fusion.txt' if 'RRF' in name else '.txt')
    output = runfile.removesuffix('.txt') + '.json'
    values = dict(RETRIEVAL_DEFAULTS, **topic_set, topics=topics, hits=hits,
                  run=runfile, output=output,
                  dkrr=os.path.join(directory, f'run.odqa.DPR-DKRR.{topics}.txt'),
                  gar=os.path.join(directory, f'run.odqa.GarT5-RRF.{topics}.fusion.txt'))
    for part in ('answers', 'titles', 'sentences'):
        values[part] = f'{prefix}.{part}.txt'
    # Expand whole arguments before quoting so paths with spaces remain intact.
    commands = [join([Template(arg).substitute(values) for arg in split(cmd)])
                for cmd in entry['command'].split(' && ')]
    # The final artifact is DPR JSON: existing TREC runs still need conversion.
    return output, join(['sh', '-c', ' &&\n'.join(commands)])


def generate_report(args):
    row_template = Template(read_file('odqa_html_table_row.template'))
    rows = []
    for row_cnt, entry in enumerate(yaml.safe_load(read_file('odqa.yaml'))['conditions'], start=1):
        values = dict(table_cnt=1, row_cnt=row_cnt, model=escape(entry['display']))
        for topic in entry['topics']:
            dataset = topic['dataset']
            output, command = get_run_command('odqa', entry, topic, args.directory)
            retrieval, conversion = split(command)[2].rsplit(' &&\n', 1)
            values[f'{dataset}_cmd'] = escape(' &&\n'.join(format_command(cmd) for cmd in retrieval.split(' &&\n')))
            values[f'{dataset}_convert'] = escape(format_command(conversion))
            values[f'{dataset}_eval'] = escape('\n\n'.join(
                format_command(get_eval_command(topic, metric, output))
                for expected in topic['scores'] for metric in expected))
            values[f'{dataset}_note'] = (
                '<p>Generate the input runs using the DPR-DKRR and GarT5-RRF conditions above.</p>'
                if retrieval.startswith('python -m pyserini.fusion ') else '')
            for expected in topic['scores']:
                for metric, score in expected.items():
                    values[f'{dataset}_{metric}'] = f'{score:.4f}'
        rows.append(row_template.substitute(values))
    tables = Template(read_file('odqa_html_table.template')).substitute(desc='Models', rows='\n'.join(rows))
    with open(args.output, 'w') as out:
        out.write(Template(read_file('odqa_html.template')).substitute(
            title='Pyserini: Open-Domain QA Datasets', tables=tables))



if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Run reproductions for ODQA datasets.')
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
    if args.list_conditions:
        list_conditions()
        sys.exit()
    if not args.all and not args.condition:
        parser.error('Must specify --condition or --all.')
    if args.condition and args.condition not in models:
        parser.error(f'Unknown condition: {args.condition}')
    if args.all and args.condition:
        parser.error('Specify either --all or --condition.')
    run_conditions('odqa', get_run_command, condition=None if args.all else args.condition,
                   directory=args.directory, dry_run=args.dry_run,
                   print_commands=args.print_commands)
