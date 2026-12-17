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
import re
import sys
from collections import defaultdict
from functools import partial
from shlex import quote
from string import Template

import yaml

from pyserini.util import resolve_device

from . import _atomic_images
from ._base import (
    format_eval_command,
    format_run_command,
    get_condition_names,
    read_file,
    run_conditions,
)


def generate_report(args):
    atomic_models = []
    table = defaultdict(lambda: defaultdict(lambda: defaultdict(lambda: 0.0)))
    commands = defaultdict(lambda: defaultdict(lambda: ''))
    eval_commands = defaultdict(lambda: defaultdict(lambda: ''))

    html_template = read_file('atomic_html.template')
    row_template = read_file('atomic_html_row.template')

    with importlib.resources.files('pyserini.2cr').joinpath('atomic.yaml').open('r') as f:
        yaml_data = yaml.safe_load(f)
        for condition in yaml_data['conditions']:
            name = condition['name']

            for topic_set in condition['topics']:
                model = topic_set['model']
                if model not in atomic_models:
                    atomic_models.append(model)

                runfile, cmd = get_run_command('atomic', condition, topic_set, args.directory)
                commands[model][name] = format_run_command(cmd)

                for expected in topic_set['scores']:
                    for metric in expected:
                        eval_cmd = f'python -m pyserini.eval.trec_eval {topic_set["metric_definitions"][metric]} {topic_set["eval_key"]} {quote(runfile)}'
                        eval_commands[model][name] += format_eval_command(eval_cmd) + '\n\n'

                        table[model][name][metric] = expected[metric]
        
        row_cnt = 1
        html_rows = []
        for model in atomic_models:
            s = Template(row_template)
            s = s.substitute(row_cnt=row_cnt,
                             model=model,
                             s1=f'{table[model]["large-t2i"]["MRR@10"]:8.4f}',
                             s2=f'{table[model]["large-t2i"]["R@10"]:8.4f}',
                             s3=f'{table[model]["large-t2i"]["R@1000"]:8.4f}',
                             s4=f'{table[model]["large-i2t"]["MRR@10"]:8.4f}',
                             s5=f'{table[model]["large-i2t"]["R@10"]:8.4f}',
                             s6=f'{table[model]["large-i2t"]["R@1000"]:8.4f}',
                             s7=f'{table[model]["base-t2i"]["MRR@10"]:8.4f}',
                             s8=f'{table[model]["base-t2i"]["R@10"]:8.4f}',
                             s9=f'{table[model]["base-t2i"]["R@1000"]:8.4f}',
                             s10=f'{table[model]["base-i2t"]["MRR@10"]:8.4f}',
                             s11=f'{table[model]["base-i2t"]["R@10"]:8.4f}',
                             s12=f'{table[model]["base-i2t"]["R@1000"]:8.4f}',
                             s13=f'{table[model]["small-t2i"]["MRR@10"]:8.4f}',
                             s14=f'{table[model]["small-t2i"]["R@10"]:8.4f}',
                             s15=f'{table[model]["small-t2i"]["R@1000"]:8.4f}',
                             s16=f'{table[model]["small-i2t"]["MRR@10"]:8.4f}',
                             s17=f'{table[model]["small-i2t"]["R@10"]:8.4f}',
                             s18=f'{table[model]["small-i2t"]["R@1000"]:8.4f}',
                             cmd1=commands[model]['large-t2i'],
                             cmd2=commands[model]['large-i2t'],
                             cmd3=commands[model]['base-t2i'],
                             cmd4=commands[model]['base-i2t'],
                             cmd5=commands[model]['small-t2i'],
                             cmd6=commands[model]['small-i2t'],
                             eval_cmd1=eval_commands[model]['large-t2i'].rstrip(),
                             eval_cmd2=eval_commands[model]['large-i2t'].rstrip(),
                             eval_cmd3=eval_commands[model]['base-t2i'].rstrip(),
                             eval_cmd4=eval_commands[model]['base-i2t'].rstrip(),
                             eval_cmd5=eval_commands[model]['small-t2i'].rstrip(),
                             eval_cmd6=eval_commands[model]['small-i2t'].rstrip(),
                             )

            s = s.replace('0.0000', '----')
            html_rows.append(s)
            row_cnt += 1

        all_rows = '\n'.join(html_rows)
        with open(args.output, 'w') as out:
            out.write(Template(html_template).substitute(title='Pyserini: AToMiC', rows=all_rows))


def get_run_command(collection, condition, topic_set, directory='', *, cached=False, device='cpu'):
    model = topic_set['model']
    name = condition['name']
    modality = 'text' if name.endswith('-t2i') else 'image'
    topics = f'atomic.validation.{modality}.{model}'
    if cached:
        source = 'v0.2.1-text' if modality == 'text' else 'v0.2-image'
        encoder = f'--encoded-queries atomic-{source}-{model}-validation'
    else:
        encoder = f'--encoder-class atomic --encoder {model}'
        if modality == 'image':
            topics = _atomic_images.IMAGE_QUERY_TOPICS.as_posix()
            encoder += ' --multimodal'
        collection += '.live'
        if device != 'cpu':
            encoder += f' --device {quote(device)}'
            collection += f'.{device.replace(":", "")}'

    runfile = os.path.join(directory, f'run.{collection}.{model}.{name}.txt')
    command = Template(condition['command']).substitute(
        model=model, topics=topics, encoder=encoder, batch_size=256 if cached else 32, output=quote(runfile))

    return runfile, command


def needs_image_queries(command, condition, directory):
    conditions = yaml.safe_load(read_file('atomic.yaml'))['conditions']
    return any(
        not os.path.exists(command('atomic', entry, topic, directory)[0])
        for entry in conditions
        if entry['name'].endswith('-i2t') and (condition is None or entry['name'] == condition)
        for topic in entry['topics']
    )


def main():
    parser = argparse.ArgumentParser(description='Run reproductions for AToMiC.')
    parser.add_argument('--generate-report', action='store_true', default=False, help='Generate report.')
    parser.add_argument('--output', type=str, help='File to store report.', required=False)
    parser.add_argument('--list-conditions', action='store_true', default=False, help='List available conditions.')
    parser.add_argument('--cached', action='store_true', help='Use the original cached query embeddings and reference scores.')
    parser.add_argument('--device', default='auto', help='Device for live query encoding. Auto uses CUDA when available, otherwise CPU.')
    parser.add_argument('--all', action='store_true', default=False, help='Run all conditions.')
    parser.add_argument('--condition', type=str, help='Condition to run.', required=False)
    parser.add_argument('--directory', type=str, help='Base directory.', default='', required=False)
    parser.add_argument('--dry-run', action='store_true', default=False, help='Show expected scores without executing retrieval or evaluation.')
    parser.add_argument('--print-commands', action='store_true', default=False, help='Print retrieval and evaluation commands.')
    args = parser.parse_args()

    if args.device == 'cuda':
        args.device = 'cuda:0'
    if not re.fullmatch(r'auto|cpu|cuda:[0-9]+', args.device):
        parser.error('--device must be auto, cpu, cuda, or cuda:<GPU index>.')
    if args.device.startswith('cuda:') and (args.cached or args.generate_report):
        parser.error('CUDA device selection applies only to live retrieval runs.')

    if args.generate_report:
        if args.cached:
            parser.error('--cached applies only to retrieval runs.')
        if not args.output:
            parser.error('Must specify report filename with --output.')

        generate_report(args)
        sys.exit()

    condition_names = get_condition_names('atomic.yaml')

    if args.list_conditions:
        print('\n'.join(condition_names))
        sys.exit()
    
    if not args.all and not args.condition:
        parser.error('Must specify --condition or --all.')
        
    if args.condition and args.condition not in condition_names:
        parser.error(f'Unknown condition: {args.condition}')

    if args.all and args.condition:
        parser.error('Specify either --all or --condition.')

    device = 'cpu' if args.cached else args.device
    if device == 'auto':
        import torch
        device = 'cuda:0' if torch.cuda.is_available() else 'cpu'

    if device.startswith('cuda:') and not args.dry_run:
        if resolve_device(device, backend='torch') == 'cpu':
            parser.error(f'AToMiC query encoder cannot use requested device {device!r}.')

    command = partial(get_run_command, cached=args.cached, device=device)
    if (not args.cached and not args.dry_run
            and needs_image_queries(command, args.condition, args.directory)
            and not _atomic_images.image_queries_ready()):
        print('Preparing AToMiC validation images. The first run may scan about 174 GB of source data.', flush=True)
        try:
            _atomic_images.prepare_validation_images()
        except Exception as error:
            parser.error(
                f'Could not prepare AToMiC validation images. {error}\n'
                f'For Hub access, request access at https://huggingface.co/datasets/{_atomic_images.IMAGE_DATASET} '
                'and authenticate with `hf auth login` before retrying. '
                'For local Parquet shards, run python -m scripts.atomic.prepare_images --dataset /path/to/shards.'
            )

    run_conditions('atomic', command,
                   condition=args.condition, directory=args.directory,
                   dry_run=args.dry_run, print_commands=args.print_commands,
                   scores_key='cached_scores' if args.cached else 'scores')


if __name__ == '__main__':
    main()
