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

import os
import tempfile
import unittest

import faiss
import numpy as np

from pyserini.encode import QueryEncoder
from pyserini.encode.optional._faiss import FaissRepresentationWriter
from pyserini.encode.optional._pca import PcaEncoder
from pyserini.search.faiss import (
    BinaryDenseFaissSearcher,
    DenseVectorAveragePrf,
    FaissSearcher,
)


class _Fp16QueryEncoder(QueryEncoder):
    def __init__(self, vectors_by_query, with_batch=False):
        self._vectors = {
            k: np.asarray(v, dtype=np.float16) for k, v in vectors_by_query.items()
        }
        if with_batch:
            self.encode_batch = self._encode_batch

    def encode(self, query: str, **kwargs):
        return self._vectors[query]

    def _encode_batch(self, queries):
        return np.stack([self._vectors[q] for q in queries], axis=0).astype(np.float16)


class _Fp16BinaryDenseQueryEncoder(QueryEncoder):
    def __init__(self, dense_by_query, sparse_by_query):
        self._dense = {
            k: np.asarray(v, dtype=np.float16) for k, v in dense_by_query.items()
        }
        self._sparse = {
            k: np.asarray(v, dtype=np.float16) for k, v in sparse_by_query.items()
        }

    def encode(self, query: str, **kwargs):
        return {'dense': self._dense[query], 'sparse': self._sparse[query]}


class _StrictFaissIndexProxy:
    """Wraps a real FAISS index and asserts inputs are already C-contiguous float32."""

    def __init__(self, inner):
        self._inner = inner
        self.seen = []

    def _check(self, x):
        if not isinstance(x, np.ndarray) or x.dtype != np.float32:
            raise TypeError(f'Expected np.float32 ndarray, got {getattr(x, "dtype", type(x))}')
        if not x.flags['C_CONTIGUOUS']:
            raise ValueError('Expected C-contiguous float32 ndarray')
        self.seen.append(x)

    def search(self, x, k):
        self._check(x)
        return self._inner.search(x, k)

    def search_and_reconstruct(self, x, k):
        self._check(x)
        return self._inner.search_and_reconstruct(x, k)

    def add(self, x):
        self._check(x)
        return self._inner.add(x)

    def __getattr__(self, name):
        return getattr(self._inner, name)


class TestFaissFp32Cast(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.index_dir = os.path.join(self.tmpdir.name, 'dense_index')
        os.makedirs(self.index_dir, exist_ok=True)
        self.dim = 8

        docs = np.array(
            [
                [1.0, 0.0, 0.0, 0.0, 0.5, 0.0, 0.0, 0.0],
                [0.0, 1.0, 0.0, 0.0, 0.0, 0.5, 0.0, 0.0],
                [0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.5, 0.0],
            ],
            dtype=np.float32,
        )
        index = faiss.IndexFlatIP(self.dim)
        index.add(docs)
        faiss.write_index(index, os.path.join(self.index_dir, 'index'))
        with open(os.path.join(self.index_dir, 'docid'), 'w', encoding='utf-8') as f:
            f.writelines(f'{docid}\n' for docid in ('d0', 'd1', 'd2'))

        self.q_vecs = {
            'q0': [1.0, 0.1, 0.0, 0.0, 0.5, 0.0, 0.0, 0.0],
            'q1': [0.0, 1.0, 0.1, 0.0, 0.0, 0.5, 0.0, 0.0],
        }

    def tearDown(self):
        self.tmpdir.cleanup()

    def test_faiss_searcher_fp16_query_encoder_single_batch_and_prf(self):
        for with_batch in (False, True):
            encoder = _Fp16QueryEncoder(self.q_vecs, with_batch=with_batch)
            searcher = FaissSearcher(self.index_dir, encoder)
            proxy = _StrictFaissIndexProxy(searcher.index)
            searcher.index = proxy

            hits = searcher.search('q0', k=2)
            self.assertEqual([h.docid for h in hits], ['d0', 'd1'])

            batch_hits = searcher.batch_search(['q0', 'q1'], ['id0', 'id1'], k=2)
            self.assertEqual([h.docid for h in batch_hits['id0']], ['d0', 'd1'])
            self.assertEqual([h.docid for h in batch_hits['id1']], ['d1', 'd2'])

            emb_q, prf_cands = searcher.search('q0', k=2, return_vector=True)
            self.assertEqual(emb_q.dtype, np.float32)
            self.assertTrue(emb_q.flags['C_CONTIGUOUS'])
            prf_emb = DenseVectorAveragePrf().get_prf_q_emb(emb_q[0], prf_cands)
            prf_hits = searcher.search(np.expand_dims(prf_emb, axis=0), k=2)
            self.assertEqual(prf_hits[0].docid, 'd0')

            q_embs, batch_prf_cands = searcher.batch_search(
                ['q0', 'q1'], ['id0', 'id1'], k=2, return_vector=True
            )
            self.assertEqual(q_embs.dtype, np.float32)
            self.assertTrue(q_embs.flags['C_CONTIGUOUS'])
            self.assertEqual(batch_prf_cands['id0'][0].docid, 'd0')

    def test_faiss_searcher_non_contiguous_and_zero_copy_fp32(self):
        encoder = _Fp16QueryEncoder(self.q_vecs)
        searcher = FaissSearcher(self.index_dir, encoder)
        proxy = _StrictFaissIndexProxy(searcher.index)
        searcher.index = proxy

        raw = np.array([self.q_vecs['q0'], self.q_vecs['q1']], dtype=np.float16)
        fortran_batch_fp16 = np.asfortranarray(raw)
        self.assertFalse(fortran_batch_fp16.flags['C_CONTIGUOUS'])
        batch_hits = searcher.batch_search(fortran_batch_fp16, ['id0', 'id1'], k=2)
        self.assertEqual([h.docid for h in batch_hits['id0']], ['d0', 'd1'])
        self.assertEqual([h.docid for h in batch_hits['id1']], ['d1', 'd2'])

        wide = np.zeros((1, self.dim * 2), dtype=np.float16)
        wide[0, ::2] = np.asarray(self.q_vecs['q0'], dtype=np.float16)
        strided_single = wide[:, ::2]
        self.assertFalse(strided_single.flags['C_CONTIGUOUS'])
        single_hits = searcher.search(strided_single, k=2)
        self.assertEqual([h.docid for h in single_hits], ['d0', 'd1'])

        # Already C-contiguous float32 arrays should not be copied unnecessarily.
        proxy.seen.clear()
        ready_single = np.array([self.q_vecs['q0']], dtype=np.float32)
        searcher.search(ready_single, k=2)
        self.assertIs(proxy.seen[-1], ready_single)

        ready_batch = np.array(
            [self.q_vecs['q0'], self.q_vecs['q1']], dtype=np.float32
        )
        searcher.batch_search(ready_batch, ['id0', 'id1'], k=2)
        self.assertIs(proxy.seen[-1], ready_batch)

    def test_pca_encoder_casts_fp16_query_embeddings_to_fp32(self):
        pca_path = os.path.join(self.tmpdir.name, 'pca.faiss')
        rng = np.random.default_rng(42)
        train_x = rng.standard_normal((64, self.dim), dtype=np.float32)
        pca = faiss.PCAMatrix(self.dim, 4)
        pca.train(train_x)
        faiss.write_VectorTransform(pca, pca_path)

        base_encoder = _Fp16QueryEncoder(self.q_vecs, with_batch=True)
        pca_encoder = PcaEncoder(base_encoder, pca_path)
        real_apply = pca_encoder.pca_mat.apply_py
        seen_inputs = []

        def strict_apply(x):
            if not isinstance(x, np.ndarray) or x.dtype != np.float32 or not x.flags['C_CONTIGUOUS']:
                raise TypeError(f'Expected C-contiguous float32, got {getattr(x, "dtype", type(x))}')
            seen_inputs.append(x)
            return real_apply(x)

        pca_encoder.pca_mat = type('_PcaProxy', (), {'apply_py': staticmethod(strict_apply)})()

        single_out = pca_encoder.encode('q0')
        self.assertEqual(single_out.shape, (4,))
        self.assertEqual(single_out.dtype, np.float32)

        batch_base = type(
            '_BatchInputEncoder',
            (),
            {'encode': lambda self_, texts, **kw: base_encoder.encode_batch(texts)},
        )()
        pca_batch_encoder = PcaEncoder(batch_base, pca_path)
        pca_batch_encoder.pca_mat = pca_encoder.pca_mat
        batch_out = pca_batch_encoder.encode(['q0', 'q1'])
        self.assertEqual(batch_out.shape, (2, 4))
        self.assertEqual(batch_out.dtype, np.float32)
        self.assertEqual(len(seen_inputs), 2)

    def test_faiss_representation_writer_casts_fp16_vectors_to_fp32(self):
        out_dir = os.path.join(self.tmpdir.name, 'encoded_faiss')
        writer = FaissRepresentationWriter(out_dir, dimension=self.dim)
        real_index = writer.index
        proxy = _StrictFaissIndexProxy(real_index)
        fp16_vecs = np.array([self.q_vecs['q0'], self.q_vecs['q1']], dtype=np.float16)

        with writer:
            writer.index = proxy
            writer.write({'id': ['doc_a', 'doc_b'], 'vector': fp16_vecs})
            writer.index = real_index

        self.assertEqual(len(proxy.seen), 1)
        index = faiss.read_index(os.path.join(out_dir, 'index'))
        self.assertEqual(index.ntotal, 2)
        reconstructed = index.reconstruct_n(0, 2)
        np.testing.assert_allclose(
            reconstructed, fp16_vecs.astype(np.float32), rtol=1e-3, atol=1e-3
        )

    def test_binary_dense_searcher_fp16_query_embeddings(self):
        bin_dir = os.path.join(self.tmpdir.name, 'bin_index')
        os.makedirs(bin_dir, exist_ok=True)
        dim = 16
        raw_bin = faiss.IndexBinaryFlat(dim)
        bin_index = faiss.IndexBinaryIDMap(raw_bin)
        doc_bits = np.array([[0xFF, 0x00], [0x00, 0xFF]], dtype=np.uint8)
        doc_ids = np.array([101, 202], dtype=np.int64)
        bin_index.add_with_ids(doc_bits, doc_ids)
        faiss.write_index_binary(bin_index, os.path.join(bin_dir, 'index'))

        dense_q = {'q': [1.0] * 8 + [-1.0] * 8}
        sparse_q = {'q': [1.0] * 8 + [-1.0] * 8}
        encoder = _Fp16BinaryDenseQueryEncoder(dense_q, sparse_q)
        searcher = BinaryDenseFaissSearcher(bin_dir, encoder)

        hits = searcher.search('q', k=2, binary_k=2, rerank=True)
        self.assertEqual([h.docid for h in hits], ['101', '202'])
        self.assertEqual(np.asarray(hits[0].score).dtype, np.float32)


if __name__ == '__main__':
    unittest.main()
