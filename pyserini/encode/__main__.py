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
import inspect
import sys
import warnings

from pyserini.encode import AutoDocumentEncoder
from pyserini.encode import document_encoder_class_map, MMEB_IMPORT_ERROR
from pyserini.encode import OPENAI_API_RETRY_DELAY
from pyserini.encode import JsonlRepresentationWriter, JsonlCollectionIterator
from pyserini.util import resolve_device


def _warn_if_document_fp16_is_ignored(encoder, fp16: bool) -> None:
    """Warn when ``--fp16`` targets a document encoder without an fp16 parameter."""
    parameters = inspect.signature(encoder.encode).parameters
    kwargs_fp16_classes = {
        "MMEBCorpusEncoder",
        "Qwen3DocumentEncoder",
        "UniIRCorpusEncoder",
    }
    accepts_fp16_via_kwargs = (
        type(encoder).__name__ in kwargs_fp16_classes
        and any(
            parameter.kind is inspect.Parameter.VAR_KEYWORD
            for parameter in parameters.values()
        )
    )
    if fp16 and "fp16" not in parameters and not accepts_fp16_via_kwargs:
        warnings.warn(
            f"--fp16 is not implemented for document encoder '{type(encoder).__name__}' and will be ignored.",
            UserWarning,
            stacklevel=3,
        )


def init_encoder(encoder, encoder_class, device, **encoder_kwargs):
    """Initialize a document encoder, forwarding only options supported by its class."""
    pooling = encoder_kwargs.pop('pooling', 'cls')
    l2_norm = encoder_kwargs.pop('l2_norm', False)
    prefix = encoder_kwargs.pop('prefix', None)
    multimodal = encoder_kwargs.pop('multimodal', False)
    explicit_truncate = encoder_kwargs.pop('explicit_truncate', False)
    if encoder_kwargs:
        raise TypeError(f'Unknown encoder options: {", ".join(sorted(encoder_kwargs))}')

    device = resolve_device(device, backend='torch')
    _encoder_class = encoder_class

    # determine encoder_class
    if encoder_class is not None:
        encoder_class = document_encoder_class_map[encoder_class]
    else:
        # if any class keyword was matched in the given encoder name,
        # use that encoder class
        for class_keyword in document_encoder_class_map:
            if class_keyword in encoder.lower():
                encoder_class = document_encoder_class_map[class_keyword]
                break

        # if none of the class keyword was matched,
        # use the AutoDocumentEncoder
        if encoder_class is None:
            _encoder_class = "auto"
            encoder_class = AutoDocumentEncoder

    # prepare arguments to encoder class
    kwargs = dict(model_name=encoder, device=device)
    if _encoder_class == 'sentence-transformers' or 'sentence-transformers' in encoder:
        kwargs.update(dict(pooling='mean', l2_norm=True))
    if _encoder_class == 'contriever' or 'contriever' in encoder:
        kwargs.update(dict(pooling='mean', l2_norm=False))
    if _encoder_class == 'auto':
        kwargs.update(dict(pooling=pooling, l2_norm=l2_norm, prefix=prefix))
    if _encoder_class == 'clip' or 'clip' in encoder:
        kwargs.update(dict(l2_norm=True, prefix=prefix, multimodal=multimodal))
    if _encoder_class == 'uniir':
        kwargs.update(dict(l2_norm=True))
        if encoder_class is None: # check if the uniir-for-pyserini package is installed
            raise ValueError("UniIR's corpus encoder class is not available (as the uniir-for-pyserini package is not installed or CLIP is not installed). Please run 'pip install pyserini[optional]' to install the uniir-for-pyserini package and run 'pip install git+https://github.com/openai/CLIP.git' to install CLIP.")
    if _encoder_class == 'qwen3':
        kwargs.update(dict(l2_norm=l2_norm, prefix=prefix, explicit_truncate=explicit_truncate))
    if _encoder_class == 'dse' or 'dse' in encoder.lower():
        kwargs.update(dict(l2_norm=True, multimodal=multimodal, pooling=pooling))
    if _encoder_class == 'mmeb':
        kwargs.update(dict(l2_norm=l2_norm, pooling=pooling))
        if encoder_class is None:
            raise ValueError(f"MMEB's corpus encoder class is not available. Have you installed the vlm2vec-for-pyserini package? Detailed stack trace:\n {MMEB_IMPORT_ERROR}")
    return encoder_class(**kwargs)


def parse_args(parser, commands):
    # Divide argv by commands
    split_argv = [[]]
    for c in sys.argv[1:]:
        if c in commands.choices:
            split_argv.append([c])
        else:
            split_argv[-1].append(c)
    # Initialize namespace
    args = argparse.Namespace()
    for c in commands.choices:
        setattr(args, c, None)
    # Parse each command
    parser.parse_args(split_argv[0], namespace=args)  # Without command
    for argv in split_argv[1:]:  # Commands
        n = argparse.Namespace()
        setattr(args, argv[0], n)
        parser.parse_args(argv, namespace=n)
    return args


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    commands = parser.add_subparsers(title='sub-commands')
    input_parser = commands.add_parser('input')
    input_parser.add_argument('--corpus', type=str,
                              help='directory that contains corpus files to be encoded, in jsonl format.',
                              required=True)
    input_parser.add_argument('--fields', help='fields that contents in jsonl has (in order)',
                              nargs='+', default=['text'], required=False)
    input_parser.add_argument('--docid-field',
                              help='name of document id field name. If you have a custom id with a name other than "id", "_id" or "docid", then use this argument',
                              default=None, required=False)
    input_parser.add_argument('--delimiter', help='delimiter for the fields', default='\n', required=False)
    input_parser.add_argument('--shard-id', type=int, help='shard-id 0-based', default=0, required=False)
    input_parser.add_argument('--shard-num', type=int, help='number of shards', default=1, required=False)

    output_parser = commands.add_parser('output')
    output_parser.add_argument('--embeddings', type=str, help='directory to store encoded corpus', required=True)
    output_parser.add_argument('--to-faiss', action='store_true', default=False)

    encoder_parser = commands.add_parser('encoder')
    encoder_parser.add_argument('--encoder', type=str, help='encoder name or path', required=True)
    encoder_parser.add_argument('--encoder-class', type=str, required=False, default=None,
                                choices=["dpr", "bpr", "tct_colbert", "ance", "sentence-transformers", "openai-api", "auto", "contriever", "arctic", "splade", "sparseup", "slideon", "uniir", "qwen3", "dse", "mmeb"],
                                help='which query encoder class to use. `default` would infer from the args.encoder')
    encoder_parser.add_argument('--fields', help='fields to encode', nargs='+', default=['text'], required=False)
    encoder_parser.add_argument('--multimodal', action='store_true', default=False)
    encoder_parser.add_argument('--batch-size', type=int, help='batch size', default=64, required=False)
    encoder_parser.add_argument('--max-length', type=int, help='max length', default=256, required=False)
    encoder_parser.add_argument('--dimension', type=int, help='dimension', default=768, required=False)
    encoder_parser.add_argument('--device', type=str, help='device cpu or cuda [cuda:0, cuda:1...]',
                                default='cuda:0', required=False)
    encoder_parser.add_argument('--fp16', action='store_true', default=False)
    encoder_parser.add_argument('--add-sep', action='store_true', default=False)
    encoder_parser.add_argument('--pooling', type=str, default='cls', help='for auto classes, allow the ability to dictate pooling strategy', choices=['cls', 'mean', 'last', 'eos'], required=False)
    encoder_parser.add_argument('--l2-norm', action='store_true', help='whether to normalize embedding', default=False, required=False)
    encoder_parser.add_argument('--prefix', type=str, help='prefix of document input', default=None, required=False)
    encoder_parser.add_argument('--use-openai', help='use OpenAI text-embedding-ada-002 to retreive embeddings', action='store_true', default=False)
    encoder_parser.add_argument('--rate-limit', type=int, help='rate limit of the requests per minute for OpenAI embeddings', default=3500, required=False)
    encoder_parser.add_argument('--explicit-truncate', action='store_true', default=False, required=False)

    args = parse_args(parser, commands)
    delimiter = args.input.delimiter.replace("\\n", "\n")  # argparse would add \ prior to the passed '\n\n'
    encoder_kwargs = {
        key: value for key, value in vars(args.encoder).items()
        if key in ('pooling', 'l2_norm', 'prefix', 'multimodal',
                   'explicit_truncate')
    }
    encoder = init_encoder(
        args.encoder.encoder,
        args.encoder.encoder_class,
        args.encoder.device,
        **encoder_kwargs,
    )
    _warn_if_document_fp16_is_ignored(encoder, args.encoder.fp16)

    if args.output.to_faiss:
        from pyserini.encode.optional import FaissRepresentationWriter
        embedding_writer = FaissRepresentationWriter(args.output.embeddings, dimension=args.encoder.dimension)
    else:
        embedding_writer = JsonlRepresentationWriter(args.output.embeddings)
    collection_iterator = JsonlCollectionIterator(args.input.corpus, args.input.fields, args.input.docid_field, delimiter)

    if args.encoder.use_openai:
        batch_size = int(args.encoder.rate_limit / (60 / OPENAI_API_RETRY_DELAY))
    else:
        batch_size = args.encoder.batch_size
    
    with embedding_writer:
        for batch_info in collection_iterator(batch_size, args.input.shard_id, args.input.shard_num):
            kwargs = {
                'fp16': args.encoder.fp16,
                'max_length': args.encoder.max_length,
                'add_sep': args.encoder.add_sep,
            }
            # Prepare input_kwargs for the encoder
            if not args.encoder.multimodal:
                kwargs['texts'] = batch_info['text'] # pyserini text encoders takes 'texts' as default input
            for field_name in args.encoder.fields:
                kwargs[f'{field_name}s'] = batch_info[field_name] 
            
            embeddings = encoder.encode(**kwargs)
            batch_info['vector'] = embeddings
            embedding_writer.write(batch_info, args.input.fields)
