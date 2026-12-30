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

import io
import json
import os
import tempfile
import unittest
from collections.abc import Mapping
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError

from pyserini import prebuilt_index_info as indexes

from pyserini.prebuilt_index_info import _PrebuiltIndexCatalog, TF_INDEX_INFO, TF_INDEX_INFO_RETECO


class PrefixFilteredMapping(Mapping):
    def __init__(self, prefix, values):
        self.prefix = prefix
        self.values = values
        self.loads = 0

    def _load(self):
        self.loads += 1
        return self.values

    def __getitem__(self, key):
        return self._load()[key]

    def __iter__(self):
        return iter(self._load())

    def __len__(self):
        return len(self._load())

    def __contains__(self, key):
        if not key.startswith(self.prefix):
            return False
        return key in self._load()


class TestPrebuiltIndexCache(unittest.TestCase):
    def setUp(self):
        cache = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.dict(os.environ, {'PYSERINI_CACHE': cache}))
        self.urlopen = self.enterContext(patch.object(indexes, 'urlopen'))
        self.url = indexes._prebuilt_indexes_url('faiss/test.json')
        self.path = Path(cache) / 'prebuilt-indexes' / indexes.PREBUILT_INDEXES_COMMIT / 'faiss/test.json'

    @staticmethod
    def response(size=1):
        record = dict(filename='example.tar', md5='', urls=[], size=size)
        return io.BytesIO(json.dumps({'example': record}).encode())

    def test_cache_is_shared_by_fresh_catalogs_and_scoped_to_commit(self):
        self.urlopen.side_effect = [self.response(), self.response(2)]
        for _ in range(2):
            self.assertEqual(indexes._LazyPrebuiltIndexInfoJson(self.url)['example']['size'], 1)
        self.assertEqual(json.loads(self.path.read_bytes())['example']['size'], 1)
        with patch.object(indexes, 'PREBUILT_INDEXES_COMMIT', 'a' * 40):
            url = indexes._prebuilt_indexes_url('faiss/test.json')
            self.assertEqual(indexes._LazyPrebuiltIndexInfoJson(url)['example']['size'], 2)
        self.assertEqual(self.urlopen.call_count, 2)

    def test_lucene_cache_preserves_raw_records(self):
        url = indexes._prebuilt_indexes_url('lucene/test.json')
        record = dict(name='foo', description='test', filename='x', urls=[], md5='', size=1, corpus_index='bar')
        self.urlopen.return_value = io.BytesIO(json.dumps([record]).encode())
        for _ in range(2):
            self.assertEqual(indexes._LazyLucenePrebuiltInvertedIndexJson(url)['foo']['texts'], 'bar')
        self.urlopen.assert_called_once_with(url, timeout=10)

    def test_bad_response_does_not_populate_cache(self):
        self.urlopen.return_value = io.BytesIO(b'{')
        with self.assertRaises(json.JSONDecodeError):
            len(indexes._LazyPrebuiltIndexInfoJson(self.url))
        self.assertFalse(self.path.exists())

    def test_recovers_from_interrupted_cache_file(self):
        self.path.parent.mkdir(parents=True)
        for bad in (b'{', b'null', b'{"message": "try again"}'):
            self.path.write_bytes(bad)
            self.urlopen.return_value = self.response()
            self.assertIn('example', indexes._LazyPrebuiltIndexInfoJson(self.url))
            self.assertIn('example', json.loads(self.path.read_bytes()))

    def test_incomplete_lucene_record_is_not_cached(self):
        url = indexes._prebuilt_indexes_url('lucene/test.json')
        self.urlopen.return_value = io.BytesIO(b'[{"name": "example"}]')
        with self.assertRaises(ValueError):
            len(indexes._LazyLucenePrebuiltInvertedIndexJson(url))
        self.assertFalse((self.path.parents[1] / 'lucene/test.json').exists())

    def test_error_object_is_not_a_faiss_catalog(self):
        self.urlopen.return_value = io.BytesIO(b'{"message": "try again"}')
        with self.assertRaises(ValueError):
            len(indexes._LazyPrebuiltIndexInfoJson(self.url))
        self.assertFalse(self.path.exists())

    @patch('time.sleep')
    def test_transient_http_error(self, sleep):
        self.urlopen.side_effect = [HTTPError(self.url, 429, 'Slow down', {'Retry-After': '3'}, None),
                                    self.response()]
        self.assertIn('example', indexes._LazyPrebuiltIndexInfoJson(self.url))
        sleep.assert_called_once_with(3)

    def test_permanent_http_error(self):
        self.urlopen.side_effect = HTTPError(self.url, 404, 'Not found', {}, None)
        with self.assertRaises(HTTPError):
            len(indexes._LazyPrebuiltIndexInfoJson(self.url))
        self.assertEqual(self.urlopen.call_count, 1)
        self.assertFalse(self.path.exists())


class TestPrebuiltIndexInfoCatalog(unittest.TestCase):
    def test_alias_lookup_resolves_to_canonical_index(self):
        catalog = _PrebuiltIndexCatalog(
            {'canonical': {'filename': 'index.tar.gz'}},
            aliases={'alias': 'canonical'})

        self.assertEqual(catalog['alias'], catalog['canonical'])

    def test_alias_lookup_resolves_to_lazy_index(self):
        source = PrefixFilteredMapping('lazy-', {'lazy-canonical': {'filename': 'lazy.tar.gz'}})
        catalog = _PrebuiltIndexCatalog(source, aliases={'lazy-alias': 'lazy-canonical'})

        self.assertEqual(catalog['lazy-alias'], {'filename': 'lazy.tar.gz'})
        self.assertEqual(source.loads, 2)

    def test_contains_skips_unrelated_prefix_filtered_sources(self):
        source = PrefixFilteredMapping('lazy-', {'lazy-canonical': {'filename': 'lazy.tar.gz'}})
        catalog = _PrebuiltIndexCatalog({'static': {'filename': 'static.tar.gz'}}, source)

        self.assertFalse('unrelated' in catalog)
        self.assertEqual(source.loads, 0)

    def test_iteration_includes_aliases(self):
        catalog = _PrebuiltIndexCatalog(
            {'canonical': {'filename': 'index.tar.gz'}},
            aliases={'alias': 'canonical'})

        self.assertEqual(list(catalog), ['canonical', 'alias'])

    def test_tf_index_info_aliases_preserve_existing_names(self):
        self.assertEqual(TF_INDEX_INFO['robust04'], TF_INDEX_INFO['disk45'])
        self.assertEqual(TF_INDEX_INFO['msmarco-passage'], TF_INDEX_INFO['msmarco-v1-passage'])

    def test_reteco_track1_indexes(self):
        self.assertEqual(len(TF_INDEX_INFO_RETECO), 13)
        self.assertEqual(sum(index['documents'] for index in TF_INDEX_INFO_RETECO.values()), 1167159)
        self.assertTrue(all(name.startswith('reteco-v1.1-track1-') for name in TF_INDEX_INFO_RETECO))

        iota = TF_INDEX_INFO['reteco-v1.1-track1-iota']
        self.assertEqual(iota['filename'], 'lucene-inverted.reteco-v1.1-track1-iota.20261017.1.6.0.tar.gz')
        self.assertEqual(iota['md5'], '5fec2d2e72d29c4687ecbdbad1b8bf17')
        self.assertEqual(iota['size'], 34011796)
        self.assertEqual(iota['documents'], 9680)
        self.assertEqual(iota['total_terms'], 3184205)
        self.assertEqual(iota['unique_terms'], 336319)


if __name__ == '__main__':
    unittest.main()
