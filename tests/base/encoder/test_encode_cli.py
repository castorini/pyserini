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

import json
import os
import pathlib as pl
import runpy
import shutil
import sys
import tarfile
import tempfile
import unittest
from random import randint
from unittest.mock import patch
from urllib.request import urlretrieve

from pyserini.search.lucene import LuceneImpactSearcher


class TestEncode(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.docids = []
        cls.texts = []

        resource_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', 'resources'))
        cls.test_file = os.path.join(resource_dir, 'simple_cacm_corpus.json')

        with open(cls.test_file) as f:
            for line in f:
                line = json.loads(line)
                cls.docids.append(line['id'])
                cls.texts.append(line['contents'])
        
        # LuceneImpactSearcher requires a pre-built index to be initialized
        r = randint(0, 10000000)
        cls.collection_url = 'https://github.com/castorini/anserini-data/raw/master/CACM/lucene9-index.cacm.tar.gz'
        cls.tarball_name = f'lucene-index.cacm-{r}.tar.gz'
        cls.index_dir = f'index-{r}/'

        urlretrieve(cls.collection_url, cls.tarball_name)

        tarball = tarfile.open(cls.tarball_name)
        tarball.extractall(cls.index_dir, filter='data')
        tarball.close()

    @staticmethod
    def assertIsFile(path):
        if not pl.Path(path).resolve().is_file():
            raise AssertionError("File does not exist: %s" % str(path))

    def test_tct_colbert_v2_encode_cmd(self):
        index_dir = 'temp_index'
        cmd = f'python -m pyserini.encode \
                  input   --corpus {self.test_file} \
                          --fields text \
                  output  --embeddings {index_dir} \
                  encoder --encoder castorini/tct_colbert-v2-hnp-msmarco \
                          --fields text \
                          --batch 1 \
                          --device cpu'
        status = os.system(cmd)
        self.assertEqual(status, 0)

        embedding_json_fn = os.path.join(index_dir, 'embeddings.jsonl')
        self.assertIsFile(embedding_json_fn)

        with open(embedding_json_fn) as f:
            embeddings = [json.loads(line) for line in f]

        self.assertListEqual([entry["id"] for entry in embeddings], self.docids)
        self.assertListEqual(
            [entry["contents"] for entry in embeddings], 
            [entry.strip() for entry in self.texts],
        )
 
        self.assertAlmostEqual(embeddings[0]['vector'][0], 0.12679848074913025, places=4)
        self.assertAlmostEqual(embeddings[0]['vector'][-1], -0.0037349488120526075, places=4)
        self.assertAlmostEqual(embeddings[2]['vector'][0], 0.03678430616855621, places=4)
        self.assertAlmostEqual(embeddings[2]['vector'][-1], 0.13209162652492523, places=4)

        shutil.rmtree(index_dir)

    def test_aggretriever_distilbert_encode_cmd(self):
        index_dir = 'temp_index'
        cmd = f'python -m pyserini.encode \
                  input   --corpus {self.test_file} \
                          --fields text \
                  output  --embeddings {index_dir} \
                  encoder --encoder castorini/aggretriever-distilbert \
                          --fields text \
                          --batch 1 \
                          --device cpu'
        status = os.system(cmd)
        self.assertEqual(status, 0)

        embedding_json_fn = os.path.join(index_dir, 'embeddings.jsonl')
        self.assertIsFile(embedding_json_fn)

        with open(embedding_json_fn) as f:
            embeddings = [json.loads(line) for line in f]

        self.assertListEqual([entry["id"] for entry in embeddings], self.docids)
        self.assertListEqual(
            [entry["contents"] for entry in embeddings], 
            [entry.strip() for entry in self.texts],
        )
        self.assertAlmostEqual(embeddings[0]['vector'][0], 0.14203716814517975, places=4)
        self.assertAlmostEqual(embeddings[0]['vector'][-1], -0.011851579882204533, places=4)
        self.assertAlmostEqual(embeddings[2]['vector'][0], 0.4780103862285614, places=4)
        self.assertAlmostEqual(embeddings[2]['vector'][-1], 0.0017992404755204916, places=4)

        shutil.rmtree(index_dir)
    
    def test_aggretriever_cocondenser_encode_cmd(self):
        index_dir = 'temp_index'
        cmd = f'python -m pyserini.encode \
                  input   --corpus {self.test_file} \
                          --fields text \
                  output  --embeddings {index_dir} \
                  encoder --encoder castorini/aggretriever-cocondenser \
                          --fields text \
                          --batch 1 \
                          --device cpu'
        status = os.system(cmd)
        self.assertEqual(status, 0)

        embedding_json_fn = os.path.join(index_dir, 'embeddings.jsonl')
        self.assertIsFile(embedding_json_fn)

        with open(embedding_json_fn) as f:
            embeddings = [json.loads(line) for line in f]

        self.assertListEqual([entry["id"] for entry in embeddings], self.docids)
        self.assertListEqual(
            [entry["contents"] for entry in embeddings], 
            [entry.strip() for entry in self.texts],
        )
        self.assertAlmostEqual(embeddings[0]['vector'][0], 0.4865410327911377, places=4)
        self.assertAlmostEqual(embeddings[0]['vector'][-1], 0.006781343836337328, places=4)
        self.assertAlmostEqual(embeddings[2]['vector'][0], 0.32751473784446716, places=4)
        self.assertAlmostEqual(embeddings[2]['vector'][-1], 0.0014184381579980254, places=4)

        shutil.rmtree(index_dir)

    def test_onnx_encode_unicoil(self):
        searcher1 = LuceneImpactSearcher(f'{self.index_dir}lucene9-index.cacm', 'SpladePlusPlusEnsembleDistil', encoder_type='onnx')

        # this function will never be called in _impact_searcher, here to check quantization correctness
        results = searcher1.encode("here is a test")
        self.assertEqual(results.get("here"), 156)
        self.assertEqual(results.get("a"), 31)
        self.assertEqual(results.get("test"), 149)

        searcher1.close()
        del searcher1

        searcher2 = LuceneImpactSearcher(f'{self.index_dir}lucene9-index.cacm', 'naver/splade-cocondenser-ensembledistil')

        # this function will never be called in _impact_searcher, here to check quantization correctness
        results = searcher2.encode("here is a test")
        self.assertEqual(results.get("here"), 156)
        self.assertEqual(results.get("a"), 31)
        self.assertEqual(results.get("test"), 149)

        searcher2.close()
        del searcher2
    
    def test_clip_encoder_cmd_text(self):
        index_dir = 'temp_index'
        cmd = f'python -m pyserini.encode \
                  input   --corpus {self.test_file} \
                          --fields text \
                  output  --embeddings {index_dir} \
                  encoder --encoder openai/clip-vit-base-patch32 \
                          --fields text \
                          --batch 1 --max-length 77 \
                          --device cpu'
        status = os.system(cmd)
        self.assertEqual(status, 0)

        embedding_json_fn = os.path.join(index_dir, 'embeddings.jsonl')
        self.assertIsFile(embedding_json_fn)

        with open(embedding_json_fn) as f:
            embeddings = [json.loads(line) for line in f]

        self.assertListEqual([entry["id"] for entry in embeddings], self.docids)
        self.assertListEqual(
            [entry["contents"] for entry in embeddings], 
            [entry.strip() for entry in self.texts],
        )
 
        self.assertAlmostEqual(embeddings[0]['vector'][0], 0.022726990282535553, places=4)
        self.assertAlmostEqual(embeddings[0]['vector'][-1], -0.02527175098657608, places=4)
        self.assertAlmostEqual(embeddings[2]['vector'][0], 0.00724585447460413, places=4)
        self.assertAlmostEqual(embeddings[2]['vector'][-1], 0.039689723402261734, places=4)

        shutil.rmtree(index_dir)
    
    def test_clip_encoder_cmd_image(self):
        # special case setup for image data
        docids = []
        texts = []

        resource_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', 'resources'))
        test_file = os.path.join(resource_dir, 'sample_collection_jsonl_image/images.small.jsonl')

        image_dir = pl.Path(test_file).parent
        
        with open(test_file) as f:
            for line in f:
                line = json.loads(line)
                docids.append(line['id'])
                texts.append(line['path'])
        
        index_dir = 'temp_index'
        cmd = f'python -m pyserini.encode \
                  input   --corpus {test_file} \
                          --fields path \
                  output  --embeddings {index_dir} \
                  encoder --encoder openai/clip-vit-base-patch32 \
                          --fields path \
                          --batch 1 --multimodal --l2-norm \
                          --device cpu'
        status = os.system(cmd)
        self.assertEqual(status, 0)

        embedding_json_fn = os.path.join(index_dir, 'embeddings.jsonl')
        self.assertIsFile(embedding_json_fn)

        with open(embedding_json_fn) as f:
            embeddings = [json.loads(line) for line in f]

        self.assertListEqual([entry["id"] for entry in embeddings], docids)
        self.assertListEqual(
            [entry["contents"] for entry in embeddings], 
            [str(pl.Path(image_dir, entry.strip())) for entry in texts],
        )
 
        self.assertAlmostEqual(embeddings[0]['vector'][0], 0.003283643862232566, places=3)
        self.assertAlmostEqual(embeddings[0]['vector'][-1], -0.055951327085494995, places=4)
        self.assertAlmostEqual(embeddings[2]['vector'][0], 0.021012384444475174, places=4)
        self.assertAlmostEqual(embeddings[2]['vector'][-1], -0.0011692788684740663, places=4)

        shutil.rmtree(index_dir)

    @classmethod
    def tearDownClass(cls):
        os.remove(cls.tarball_name)
        shutil.rmtree(cls.index_dir)


class TestEncodeNullFields(unittest.TestCase):
    def _encode(self, docs, *options):
        """Runs the command on the documents. Returns what the encoder gets and the lines written."""
        with tempfile.TemporaryDirectory() as tmp_dir, patch('pyserini.encode.AutoDocumentEncoder') as encoder_class:
            encode = encoder_class.return_value.encode
            encode.return_value = [[0.0]] * len(docs)
            corpus_path = os.path.join(tmp_dir, 'corpus.jsonl')
            with open(corpus_path, 'w') as f:
                f.writelines(json.dumps(doc) + '\n' for doc in docs)
            argv = ['pyserini.encode', 'input', '--corpus', corpus_path, '--fields', 'title', 'text',
                    'output', '--embeddings', tmp_dir,
                    'encoder', '--encoder', 'my-model', '--fields', 'title', '--device', 'cpu', *options]
            with patch.object(sys, 'argv', argv):
                runpy.run_module('pyserini.encode', run_name='__main__')
            with open(os.path.join(tmp_dir, 'embeddings.jsonl')) as f:
                return encode.call_args.kwargs, [json.loads(line)['contents'] for line in f]

    def test_null_fields_are_empty_for_text_encoders(self):
        docs = [{'id': 'doc1', 'title': None, 'text': 'my text'}, {'id': 'doc2', 'title': 'my title', 'text': None}]
        kwargs, contents = self._encode(docs)

        self.assertEqual(['', 'my title'], kwargs['titles'])
        self.assertEqual(['my text', ''], kwargs['texts'])
        self.assertEqual(['\nmy text', 'my title\n'], contents)

    def test_null_fields_stay_none_for_multimodal_encoders(self):
        kwargs, _ = self._encode([{'id': 'doc1', 'title': None, 'text': 'my text'}], '--multimodal')

        self.assertEqual([None], kwargs['titles'])


if __name__ == '__main__':
    unittest.main()
