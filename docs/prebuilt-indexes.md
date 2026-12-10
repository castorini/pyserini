# Pyserini: Prebuilt Indexes

The canonical prebuilt index catalogs are maintained in [castorini/prebuilt-indexes](https://github.com/castorini/prebuilt-indexes):

- [Lucene indexes](https://github.com/castorini/prebuilt-indexes/blob/main/docs/catalog/lucene.md): inverted, impact, flat vector, and HNSW indexes.
- [Faiss indexes](https://github.com/castorini/prebuilt-indexes/blob/main/docs/catalog/faiss.md): dense vector indexes.

Available index IDs depend on the metadata version pinned by your installed Pyserini version.
Use the Python examples below to list the indexes available in your installation, download them, and open them.

Pyserini provides a number of prebuilt Lucene indexes.
To list what's available:

```python
from pyserini.search.lucene import LuceneSearcher
LuceneSearcher.list_prebuilt_indexes()

from pyserini.index.lucene import LuceneIndexReader
LuceneIndexReader.list_prebuilt_indexes()
```

It's easy initialize a searcher from a prebuilt index:

```python
searcher = LuceneSearcher.from_prebuilt_index('robust04')
```

You can use this simple Python one-liner to download the prebuilt index:

```
python -c "from pyserini.search.lucene import LuceneSearcher; LuceneSearcher.from_prebuilt_index('robust04')"
```

The downloaded index will be in `~/.cache/pyserini/indexes/`.

It's similarly easy initialize an index reader from a prebuilt index:

```python
index_reader = LuceneIndexReader.from_prebuilt_index('robust04')
index_reader.stats()
```

The output will be:

```
{'total_terms': 174540872, 'documents': 528030, 'non_empty_documents': 528030, 'unique_terms': 923436}
```

Note that unless the underlying index was built with the `-optimize` option (i.e., merging all index segments into a single segment), `unique_terms` will show -1.
Nope, that's not a bug.

Pyserini also provides a number of prebuilt Faiss indexes.
To list what's available:

```python
from pyserini.search.faiss import FaissSearcher
FaissSearcher.list_prebuilt_indexes()
```

And to initialize a specific Faiss index:

```python
searcher = FaissSearcher.from_prebuilt_index('msmarco-v1-passage.bge-base-en-v1.5', None)
```
