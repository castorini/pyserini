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

import hashlib
import json
import os
import pickle
import warnings

import numpy as np
import pandas as pd
import torch
from tqdm import tqdm
from transformers import AutoConfig, AutoModel, AutoTokenizer, BertTokenizer, RobertaTokenizer
from transformers.utils import cached_file

from pyserini.util import download_encoded_queries


# PyTorch 2.16 rejects these legacy non-ZIP checkpoints with weights_only=True.
# Pin both the Hub revision and the SHA-256 of pytorch_model.bin for each exception.
_LEGACY_QUERY_CHECKPOINTS = {
    'sebastian-hofstaetter/distilbert-dot-tas_b-b256-msmarco': (
        'a03882cb371476b74ca3557366452cd868ac4f42',
        '6dc56a56d0f65ec2d057be4507775c47a79713f0b25f6c832a00eb6f59004a49',
    ),
    'facebook/dpr-question_encoder-single-nq-base': (
        'd04a52f6d2f96c60117a925e8c24c4043a75f265',
        '7fd8074bf164ea506267e1894b4b7579d25c56858d4890d707272557b7c7cc00',
    ),
}


def load_query_model(model_class, encoder_dir):
    try:
        return model_class.from_pretrained(encoder_dir)
    except pickle.UnpicklingError as error:
        if (encoder_dir not in _LEGACY_QUERY_CHECKPOINTS or os.path.exists(encoder_dir)
                or 'checkpoint that is not in the zipfile format' not in str(error)):
            raise

    # Unrestricted pickle loading can execute code. Verify the pinned weights before retrying.
    revision, expected_digest = _LEGACY_QUERY_CHECKPOINTS[encoder_dir]
    checkpoint = cached_file(encoder_dir, 'pytorch_model.bin', revision=revision)
    with open(checkpoint, 'rb') as f:
        if hashlib.file_digest(f, 'sha256').hexdigest() != expected_digest:
            raise ValueError(f'Refusing to load unverified checkpoint for {encoder_dir}.')

        # Transformers can drop weights_only=False when it reopens the checkpoint.
        # Load the verified file directly and pass the weights in memory instead.
        f.seek(0)
        state_dict = torch.load(f, map_location='cpu', weights_only=False)

    config = AutoConfig.from_pretrained(encoder_dir, revision=revision)
    # AutoModel expects a path, but in-memory state dicts require a None path.
    if model_class is AutoModel:
        from transformers import DistilBertModel
        model_class = DistilBertModel
    return model_class.from_pretrained(None, config=config, state_dict=state_dict)


def load_bert_tokenizer(tokenizer_name, **kwargs):
    # The upstream tokenizers WordPiece implementation emits this warning while
    # constructing BERT WordPiece tokenizers; tokenization behavior is unchanged.
    with warnings.catch_warnings():
        warnings.filterwarnings(
            'ignore',
            message='Deprecated in 0.9.0: WordPiece.__init__ will not create from files anymore.*',
            category=DeprecationWarning,
            module='transformers.models.bert.tokenization_bert',
        )
        return BertTokenizer.from_pretrained(tokenizer_name, **kwargs)


def load_auto_tokenizer(tokenizer_name, **kwargs):
    # Some AutoTokenizer paths resolve to BERT WordPiece tokenizers and emit the
    # same upstream tokenizers deprecation; tokenization behavior is unchanged.
    with warnings.catch_warnings():
        warnings.filterwarnings(
            'ignore',
            message='Deprecated in 0.9.0: WordPiece.__init__ will not create from files anymore.*',
            category=DeprecationWarning,
            module='transformers.models.bert.tokenization_bert',
        )
        try:
            return AutoTokenizer.from_pretrained(tokenizer_name, **kwargs)
        except Exception:
            fallback_kwargs = dict(kwargs)
            fallback_kwargs.setdefault('use_fast', False)
            return AutoTokenizer.from_pretrained(tokenizer_name, **fallback_kwargs)


def load_roberta_tokenizer(tokenizer_name, **kwargs):
    # The upstream tokenizers BPE implementation emits this warning while
    # constructing file-backed RoBERTa tokenizers; tokenization behavior is unchanged.
    with warnings.catch_warnings():
        warnings.filterwarnings(
            'ignore',
            message='Deprecated in 0.9.0: BPE.__init__ will not create from files anymore.*',
            category=DeprecationWarning,
            module='transformers.models.roberta.tokenization_roberta',
        )
        return RobertaTokenizer.from_pretrained(tokenizer_name, **kwargs)


class DocumentEncoder:
    def encode(self, texts, **kwargs):
        pass

    @staticmethod
    def _mean_pooling(last_hidden_state, attention_mask):
        token_embeddings = last_hidden_state
        input_mask_expanded = attention_mask.unsqueeze(-1).expand(token_embeddings.size()).float()
        sum_embeddings = torch.sum(token_embeddings * input_mask_expanded, 1)
        sum_mask = torch.clamp(input_mask_expanded.sum(1), min=1e-9)
        return sum_embeddings / sum_mask


class QueryEncoder:
    def __init__(self, encoded_queries_dir: str = None):
        self.has_model = False
        self.has_encoded_queries = False
        if encoded_queries_dir:
            self.embeddings = self._load_embeddings(encoded_queries_dir)
            self.has_encoded_queries = True

    def encode(self, query: str):
        return self.embeddings[query]

    @classmethod
    def load_encoded_queries(cls, encoded_queries: str, verbose: bool = True):
        """Build a query encoder from encoded queries; download them if necessary.

        Parameters
        ----------
        encoded_queries : str
            Registered encoded-query name or local encoded-query directory.
        verbose : bool
            Whether to print status messages.

        Returns
        -------
        QueryEncoder
            Encoder built from encoded queries.
        """
        if verbose:
            print(f'Loading encoded queries {encoded_queries}...')

        if os.path.isdir(encoded_queries):
            return cls(encoded_queries_dir=encoded_queries)

        try:
            query_dir = download_encoded_queries(encoded_queries, verbose=verbose)
        except ValueError as e:
            if verbose:
                print(str(e))
            return None

        return cls(encoded_queries_dir=query_dir)

    @staticmethod
    def _load_embeddings(encoded_queries_dir):
        df = pd.read_pickle(os.path.join(encoded_queries_dir, 'embedding.pkl'))
        return dict(zip(df['text'].tolist(), df['embedding'].tolist()))


class JsonlCollectionIterator:
    def __init__(self, collection_path: str, fields=None, docid_field=None, delimiter="\n"):
        # Assume multimodal input files are located in the same directory as the collection file
        if os.path.isdir(collection_path):
            self.collection_dir = collection_path
        else:
            self.collection_dir = os.path.dirname(collection_path)
        if fields:
            self.fields = fields
        else:
            self.fields = ['text']
        self.docid_field = docid_field
        self.delimiter = delimiter
        self.all_info = self._load(collection_path)
        self.size = len(self.all_info['id'])
        self.batch_size = 1
        self.shard_id = 0
        self.shard_num = 1

    def __call__(self, batch_size=1, shard_id=0, shard_num=1):
        self.batch_size = batch_size
        self.shard_id = shard_id
        self.shard_num = shard_num
        return self

    def __iter__(self):
        total_len = self.size
        shard_size = int(total_len / self.shard_num)
        start_idx = self.shard_id * shard_size
        end_idx = min(start_idx + shard_size, total_len)
        if self.shard_id == self.shard_num - 1:
            end_idx = total_len
        to_yield = {}
        for idx in tqdm(range(start_idx, end_idx, self.batch_size)):
            for key in self.all_info:
                to_yield[key] = self.all_info[key][idx: min(idx + self.batch_size, end_idx)]
            yield to_yield

    def _parse_fields_from_info(self, info, strict=True, strip_trailing_space=True):
        """
        :params info: dict, containing all fields as speicifed in self.fields either under 
        the key of the field name or under the key of 'contents'.  If under `contents`, this 
        function will parse the input contents into each fields based the self.delimiter
        return: List, each corresponds to the value of self.fields
        """
        n_fields = len(self.fields)

        field_check = all if strict else any
        if field_check(field in info for field in self.fields):
            return [
                info[field].strip() if field in info and info[field] else None
                for field in self.fields
            ]
            
        assert "contents" in info, f"contents not found in info: {info}"
        contents = info['contents']
        # whether to remove the final self.delimiter (especially \n)
        # in CACM, a \n is always there at the end of contents, which we want to remove;
        # but in SciFact, Fiqa, and more, there are documents that only have title but not text (e.g. "This is title\n")
        # where the trailing \n indicates empty fields
        if contents.count(self.delimiter) == n_fields:
            # the user appends one more delimiter to the end, we remove it
            if contents.endswith(self.delimiter):
                # not using .rstrip() as there might be more than one delimiters at the end
                contents = contents[:-len(self.delimiter)]
        if strip_trailing_space:
            return [field.strip(" ") for field in contents.split(self.delimiter)]
        else:
            return [field for field in contents.split(self.delimiter)]

    def _load(self, collection_path):
        filenames = []
        if os.path.isfile(collection_path):
            filenames.append(collection_path)
        else:
            for filename in os.listdir(collection_path):
                filenames.append(os.path.join(collection_path, filename))

        # Added condition since some MBEIR datasets have missing fields
        strict = True
        if any("mbeir" in filename for filename in filenames):
            strict = False

        # In Bright datasets, stripping trailing spaces drops the cosine similarity score of Pyserini's embeddings vs Diver embeddings to 0.87;
        # we keep the trailing spaces in Bright datasets to maintain the original document contents.
        strip_trailing_space = True
        if any("bright" in filename for filename in filenames):
            strip_trailing_space = False

        all_info = {field: [] for field in self.fields}
        all_info['id'] = []
        for filename in filenames:
            with open(filename) as f:
                for line_i, line in tqdm(enumerate(f)):
                    info = json.loads(line)
                    if self.docid_field:
                        _id = info.get(self.docid_field, None)
                    else:
                        _id = info.get('id', info.get('_id', info.get('docid', None)))
                    if _id is None:
                        raise ValueError(f"Cannot find f'`{self.docid_field if self.docid_field else '`id` or `_id` or `docid'}`' from {filename}.")
                    all_info['id'].append(str(_id))
                    fields_info = self._parse_fields_from_info(info, strict=strict, strip_trailing_space=strip_trailing_space)
                    if len(fields_info) != len(self.fields):
                        raise ValueError(
                            f"{len(fields_info)} fields are found at Line#{line_i} in file {filename}." \
                            f"{len(self.fields)} fields expected." \
                            f"Line content: {info['contents']}"
                        )
                    for i in range(len(fields_info)):
                        if 'path' in self.fields[i]:
                            _info = fields_info[i]
                            if _info is not None and not _info.startswith(("http://", "https://")):
                                fields_info[i] = os.path.join(self.collection_dir, fields_info[i])
                        all_info[self.fields[i]].append(fields_info[i])
        return all_info


class RepresentationWriter:
    def __enter__(self):
        pass

    def __exit__(self, exc_type, exc_val, exc_tb):
        pass

    def write(self, batch_info, fields=None):
        pass


class JsonlRepresentationWriter(RepresentationWriter):
    def __init__(self, dir_path):
        self.dir_path = dir_path
        self.filename = 'embeddings.jsonl'
        self.file = None

    def __enter__(self):
        if not os.path.exists(self.dir_path):
            os.makedirs(self.dir_path)
        self.file = open(os.path.join(self.dir_path, self.filename), 'w')

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.file.close()

    def write(self, batch_info, fields=None):
        for i in range(len(batch_info['id'])):
            contents = "\n".join([batch_info[key][i] if batch_info[key][i] is not None else "" for key in fields])
            vector = batch_info['vector'][i]
            vector = vector.tolist() if isinstance(vector, np.ndarray) else vector
            self.file.write(json.dumps({'id': batch_info['id'][i],
                                        'contents': contents,
                                        'vector': vector}) + '\n')
            
def load_head_weights(model, model_name, weight_map):
    """
    Load head weights from checkpoint for transformers 5.x compatibility.
    This function manually loads head weights from the checkpoint file.
    """

    weights_path = cached_file(model_name, 'pytorch_model.bin')
    state_dict = torch.load(weights_path, map_location='cpu', weights_only=True)
    for module_name, checkpoint_prefixes in weight_map.items():
        module = getattr(model, module_name)
        module_state_dict = {}
        if isinstance(checkpoint_prefixes, str):
            checkpoint_prefixes = [checkpoint_prefixes]
        for module_key in module.state_dict():
            checkpoint_keys = [f'{prefix}.{module_key}' for prefix in checkpoint_prefixes]
            checkpoint_key = next((key for key in checkpoint_keys if key in state_dict), None)
            if checkpoint_key is None:
                raise KeyError(checkpoint_keys[0])
            module_state_dict[module_key] = state_dict[checkpoint_key]
        module.load_state_dict(module_state_dict)
