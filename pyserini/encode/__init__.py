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

import traceback

# This has to be first, otherwise we'll get circular import errors
from ._base import QueryEncoder, DocumentEncoder, JsonlCollectionIterator, JsonlRepresentationWriter

# Then import these...
from ._aggretriever import AggretrieverDocumentEncoder, AggretrieverQueryEncoder
from ._ance import AnceEncoder, AnceDocumentEncoder, AnceQueryEncoder
from ._arctic import ArcticDocumentEncoder, ArcticQueryEncoder
from ._atomic import AtomicQueryEncoder
from ._auto import AutoQueryEncoder, AutoDocumentEncoder
from ._bpr import BprQueryEncoder
from ._cached_data import CachedDataQueryEncoder
from ._clip import ClipDocumentEncoder, ClipTextEncoder, ClipImageEncoder, ClipQueryEncoder
from ._cosdpr import CosDprEncoder, CosDprDocumentEncoder, CosDprQueryEncoder
from ._qwen3 import Qwen3DocumentEncoder, Qwen3QueryEncoder
from ._dse import DseDocumentEncoder, DseQueryEncoder
from ._dkrr import DkrrDprQueryEncoder
from ._dpr import DprDocumentEncoder, DprQueryEncoder
from ._openai import OpenAiDocumentEncoder, OpenAiQueryEncoder, OPENAI_API_RETRY_DELAY
from ._slideon import SlideOnDocumentEncoder, SlideOnQueryEncoder
from ._slim import SlimQueryEncoder
from ._sparseup import SparseUpDocumentEncoder, SparseUpQueryEncoder
from ._splade import SpladeDocumentEncoder, SpladeQueryEncoder
from ._tct_colbert import TctColBertDocumentEncoder, TctColBertQueryEncoder
from ._tok_freq import TokFreqQueryEncoder
from ._unicoil import UniCoilEncoder, UniCoilDocumentEncoder, UniCoilQueryEncoder
try:
    from pyserini.encode.optional._uniir import UniIRCorpusEncoder, UniIRQueryEncoder
except ImportError:
    UniIRCorpusEncoder = None
    UniIRQueryEncoder = None
try:
    from pyserini.encode.optional._mmeb import MMEBCorpusEncoder, MMEBQueryEncoder
    MMEB_IMPORT_ERROR = None
except Exception as e:
    MMEBCorpusEncoder = None
    MMEBQueryEncoder = None
    MMEB_IMPORT_ERROR = traceback.format_exc()


document_encoder_class_map = {
    "cosdpr": CosDprDocumentEncoder,
    "dpr": DprDocumentEncoder,
    "tct_colbert": TctColBertDocumentEncoder,
    "aggretriever": AggretrieverDocumentEncoder,
    "ance": AnceDocumentEncoder,
    "sentence-transformers": AutoDocumentEncoder,
    "unicoil": UniCoilDocumentEncoder,
    "openai-api": OpenAiDocumentEncoder,
    "auto": AutoDocumentEncoder,
    "clip": ClipDocumentEncoder,
    "contriever": AutoDocumentEncoder,
    "arctic": ArcticDocumentEncoder,
    "uniir": UniIRCorpusEncoder,
    "splade": SpladeDocumentEncoder,
    "sparseup": SparseUpDocumentEncoder,
    "slideon": SlideOnDocumentEncoder,
    "qwen3": Qwen3DocumentEncoder,
    "dse": DseDocumentEncoder,
    "mmeb": MMEBCorpusEncoder,
}

query_encoder_class_map = {
    "atomic": AtomicQueryEncoder,
    "dkrr": DkrrDprQueryEncoder,
    "cosdpr": CosDprQueryEncoder,
    "dpr": DprQueryEncoder,
    "bpr": BprQueryEncoder,
    "tct_colbert": TctColBertQueryEncoder,
    "ance": AnceQueryEncoder,
    "sentence": AutoQueryEncoder,
    "contriever": AutoQueryEncoder,
    "aggretriever": AggretrieverQueryEncoder,
    "openai-api": OpenAiQueryEncoder,
    "auto": AutoQueryEncoder,
    "clip": ClipQueryEncoder,
    "arctic": ArcticQueryEncoder,
    "uniir": UniIRQueryEncoder,
    "qwen3": Qwen3QueryEncoder,
    "dse": DseQueryEncoder,
    "mmeb": MMEBQueryEncoder,
}
