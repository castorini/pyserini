# Pyserini: Additional Documentation

## 🙋 How do I search?

Pyserini supports different types of retrieval models.
See [this guide](usage-search.md) for details on how to search common corpora in IR and NLP research
(e.g., MS MARCO, NaturalQuestions, BEIR, etc.) using indexes that we have already built for you.
Here are direct links into the guide:

+ [Traditional lexical models](usage-search.md#traditional-lexical-models) (e.g., BM25) using Lucene.
+ [Learned sparse retrieval models](usage-search.md#learned-sparse-retrieval-models) (e.g., uniCOIL, SPLADE, etc.) using Lucene.
+ [Learned dense retrieval models](usage-search.md#learned-dense-retrieval-models) (e.g., DPR, Contriever, BGE, etc.) using Lucene or Faiss.
+ [Hybrid retrieval models](usage-search.md#hybrid-retrieval-models) (e.g., dense-sparse fusion).

Once you get the top-_k_ results, you'll actually want to fetch the document text...
See [this guide](usage-fetch.md) for how.

## 🙋 How do I index my own corpus?

Well, it depends on what type of retrieval model you want to search with:

+ [Building a BM25 Index (Direct Java Implementation)](usage-index.md#building-a-bm25-index-direct-java-implementation)
+ [Building a BM25 Index (Embeddable Python Implementation)](usage-index.md#building-a-bm25-index-embeddable-python-implementation)
+ [Building a Sparse Vector Index](usage-index.md#building-a-sparse-vector-index)
+ [Building a Dense Vector Index](usage-index.md#building-a-dense-vector-index)

The steps are different for different classes of models:
[this guide](usage-index.md) (same as the links above) describes the details.

## 🙋 Additional FAQs

+ [How do I configure search?](usage-interactive-search.md#how-do-i-configure-search) (Guide to Interactive Search)
+ [How do I manually download indexes?](usage-interactive-search.md#how-do-i-manually-download-indexes) (Guide to Interactive Search)
+ [How do I clean up or delete my indexes?](usage-interactive-search.md#how-do-i-manually-remove-indexes) (Guide to Interactive Search)
+ [How do I iterate over index terms and access term statistics?](usage-indexreader.md#how-do-i-iterate-over-index-terms-and-access-term-statistics) (Index Reader API)
+ [How do I traverse postings?](usage-indexreader.md#how-do-i-traverse-postings) (Index Reader API)
+ [How do I access and manipulate term vectors?](usage-indexreader.md#how-do-i-access-and-manipulate-term-vectors) (Index Reader API)
+ [How do I compute the tf-idf or BM25 score of a document?](usage-indexreader.md#how-do-i-compute-the-tf-idf-or-BM25-score-of-a-document) (Index Reader API)
+ [How do I access basic index statistics?](usage-indexreader.md#how-do-i-access-basic-index-statistics) (Index Reader API)
+ [How do I access underlying Lucene analyzers?](usage-analyzer.md) (Analyzer API)
+ [How do I build custom Lucene queries?](usage-querybuilder.md) (Query Builder API)
+ [How do I iterate over raw collections?](usage-collection.md) (Collection API)

## ⚗️ Reproducibility: Additional Documentation

Additional reproduction guides below provide detailed step-by-step instructions.

<details>
<summary>Sparse Retrieval</summary>

### Sparse Retrieval

+ Reproducing [Robust04 baselines for ad hoc retrieval](experiments-robust04.md)
+ Reproducing the [BM25 baseline for MS MARCO V1 Passage Ranking](experiments-msmarco-passage.md)
+ Reproducing the [BM25 baseline for MS MARCO V1 Document Ranking](experiments-msmarco-doc.md)
+ Reproducing the [multi-field BM25 baseline for MS MARCO V1 Document Ranking from Elasticsearch](experiments-elastic.md)
+ Reproducing [BM25 baselines on the MS MARCO V2 Collections](experiments-msmarco-v2.md)
+ Reproducing LTR filtering experiments: [MS MARCO V1 Passage](experiments-ltr-msmarco-passage-reranking.md), [MS MARCO V1 Document](experiments-ltr-msmarco-document-reranking.md)
+ Reproducing IRST experiments on the [MS MARCO V1 Collections](experiments-msmarco-irst.md)
+ Reproducing DeepImpact: [MS MARCO V1 Passage](experiments-deepimpact.md)
+ Reproducing uniCOIL with doc2query-T5: [MS MARCO V1](experiments-unicoil.md), [MS MARCO V2](experiments-msmarco-v2-unicoil.md)
+ Reproducing uniCOIL with TILDE: [MS MARCO V1 Passage](experiments-unicoil-tilde-expansion.md), [MS MARCO V2 Passage](experiments-msmarco-v2-unicoil-tilde-expansion.md)
+ Reproducing SPLADEv2: [MS MARCO V1 Passage](experiments-spladev2.md)
+ Reproducing [Mr. TyDi experiments](https://github.com/castorini/mr.tydi/blob/main/README.md#1-bm25)
+ Reproducing [BM25 baselines for HC4](experiments-hc4-v1.0.md)
+ Reproducing [BM25 baselines for HC4 on NeuCLIR22](experiments-hc4-neuclir22.md)
+ Reproducing [SLIM experiments](experiments-slim.md)
+ [Baselines](experiments-kilt.md) for [KILT](https://github.com/facebookresearch/KILT): a benchmark for Knowledge Intensive Language Tasks
+ [Baselines](experiments-tripclick-doc.md) for [TripClick](https://tripdatabase.github.io/tripclick/): a large-scale dataset of click logs in the health domain
+ [Baselines](https://github.com/castorini/anserini/blob/master/docs/experiments-fever.md) (in Anserini) for the [FEVER (Fact Extraction and VERification)](https://fever.ai/) dataset

</details>
<details>
<summary>Dense Retrieval</summary>

### Dense Retrieval

+ Reproducing TCT-ColBERTv1 experiments: [MS MARCO V1](experiments-tct_colbert.md)
+ Reproducing TCT-ColBERTv2 experiments: [MS MARCO V1](experiments-tct_colbert-v2.md), [MS MARCO V2](experiments-msmarco-v2-tct_colbert-v2.md)
+ Reproducing [DPR experiments](experiments-dpr.md)
+ Reproducing [BPR experiments](experiments-bpr.md)
+ Reproducing [ANCE experiments](experiments-ance.md)
+ Reproducing [DistilBERT KD experiments](experiments-distilbert_kd.md)
+ Reproducing [DistilBERT Balanced Topic Aware Sampling experiments](experiments-distilbert_tasb.md)
+ Reproducing [SBERT dense retrieval experiments](experiments-sbert.md)
+ Reproducing [ADORE dense retrieval experiments](experiments-adore.md)
+ Reproducing [Vector PRF experiments](experiments-vector-prf.md)
+ Reproducing [ANCE-PRF experiments](experiments-ance-prf.md)
+ Reproducing [Mr. TyDi experiments](https://github.com/castorini/mr.tydi/blob/main/README.md#2-mdpr)
+ Reproducing [DKRR experiments](experiments-dkrr.md)

</details>
<details>
<summary>Hybrid Sparse-Dense Retrieval</summary>

### Hybrid Sparse-Dense Retrieval

+ Reproducing [uniCOIL + TCT-ColBERTv2 experiments on the MS MARCO V2 Collections](experiments-msmarco-v2-hybrid.md)

</details>
<details>
<summary>Available Corpora</summary>

### Available Corpora

| Corpora                                                                                                                                   |   Size | Checksum                           |
|:------------------------------------------------------------------------------------------------------------------------------------------|-------:|:-----------------------------------|
| [MS MARCO V1 passage: uniCOIL (noexp)](https://rgw.cs.uwaterloo.ca/JIMMYLIN-bucket0/data/msmarco-passage-unicoil-noexp.tar)               | 2.7 GB | `f17ddd8c7c00ff121c3c3b147d2e17d8` |
| [MS MARCO V1 passage: uniCOIL (d2q-T5)](https://rgw.cs.uwaterloo.ca/JIMMYLIN-bucket0/data/msmarco-passage-unicoil.tar)                    | 3.4 GB | `78eef752c78c8691f7d61600ceed306f` |
| [MS MARCO V1 doc: uniCOIL (noexp)](https://rgw.cs.uwaterloo.ca/JIMMYLIN-bucket0/data/msmarco-doc-segmented-unicoil-noexp.tar)             |  11 GB | `11b226e1cacd9c8ae0a660fd14cdd710` |
| [MS MARCO V1 doc: uniCOIL (d2q-T5)](https://rgw.cs.uwaterloo.ca/JIMMYLIN-bucket0/data/msmarco-doc-segmented-unicoil.tar)                  |  19 GB | `6a00e2c0c375cb1e52c83ae5ac377ebb` |
| [MS MARCO V2 passage: uniCOIL (noexp)](https://rgw.cs.uwaterloo.ca/JIMMYLIN-bucket0/data/msmarco_v2_passage_unicoil_noexp_0shot.tar)      |  24 GB | `d9cc1ed3049746e68a2c91bf90e5212d` |
| [MS MARCO V2 passage: uniCOIL (d2q-T5)](https://rgw.cs.uwaterloo.ca/JIMMYLIN-bucket0/data/msmarco_v2_passage_unicoil_0shot.tar)           |  41 GB | `1949a00bfd5e1f1a230a04bbc1f01539` |
| [MS MARCO V2 doc: uniCOIL (noexp)](https://rgw.cs.uwaterloo.ca/JIMMYLIN-bucket0/data/msmarco_v2_doc_segmented_unicoil_noexp_0shot_v2.tar) |  55 GB | `97ba262c497164de1054f357caea0c63` |
| [MS MARCO V2 doc: uniCOIL (d2q-T5)](https://rgw.cs.uwaterloo.ca/JIMMYLIN-bucket0/data/msmarco_v2_doc_segmented_unicoil_0shot_v2.tar)      |  72 GB | `c5639748c2cbad0152e10b0ebde3b804` |

</details>

+ [Guide to prebuilt indexes](prebuilt-indexes.md)
+ [Guide to interactive searching](usage-interactive-search.md)
+ [Guide to text classification with the 20Newsgroups dataset](experiments-20newgroups.md)
+ [Guide to working with the COVID-19 Open Research Dataset (CORD-19)](working-with-cord19.md)
+ [Guide to working with entity linking](https://github.com/castorini/pyserini/blob/master/docs/working-with-entity-linking.md)
+ [Guide to working with spaCy](https://github.com/castorini/pyserini/blob/master/docs/working-with-spacy.md)
+ [Usage of the Analyzer API](usage-analyzer.md)
+ [Usage of the Index Reader API](usage-indexreader.md)
+ [Usage of the Query Builder API](usage-querybuilder.md)
+ [Usage of the Collection API](usage-collection.md)
+ [Direct Interaction via Pyjnius](usage-pyjnius.md)

## 📜️ Release History

+ v2.6.0 (w/ Anserini v2.4.0): December 29, 2026 [[Release Notes](release-notes/release-notes-v2.6.0.md)]
+ v2.5.0 (w/ Anserini v2.4.0): November 30, 2026 [[Release Notes](release-notes/release-notes-v2.5.0.md)] [[Known Issues](release-notes/known-issues-v2.5.0.md)]
+ v2.4.0 (w/ Anserini v2.3.0): August 27, 2026 [[Release Notes](release-notes/release-notes-v2.4.0.md)]
+ v2.3.0 (w/ Anserini v2.2.0): June 14, 2026 [[Release Notes](release-notes/release-notes-v2.3.0.md)]
+ v2.2.0 (w/ Anserini v2.1.1): June 2, 2026 [[Release Notes](release-notes/release-notes-v2.2.0.md)] [[Known Issues](release-notes/known-issues-v2.2.0.md)]
+ v2.1.0 (w/ Anserini v2.1.1): May 19, 2026 [[Release Notes](release-notes/release-notes-v2.1.0.md)] [[Known Issues](release-notes/known-issues-v2.1.0.md)]
+ v2.0.0 (w/ Anserini v2.0.0): April 19, 2026 [[Release Notes](release-notes/release-notes-v2.0.0.md)] [[Known Issues](release-notes/known-issues-v2.0.0.md)]

<details>
<summary>older... (and historic notes)</summary>

+ v1.6.0 (w/ Anserini v1.7.1): April 6, 2026 [[Release Notes](release-notes/release-notes-v1.6.0.md)]
+ v1.5.0 (w/ Anserini v1.5.0): January 14, 2026 [[Release Notes](release-notes/release-notes-v1.5.0.md)]
+ v1.4.0 (w/ Anserini v1.4.0): December 16, 2025 [[Release Notes](release-notes/release-notes-v1.4.0.md)]
+ v1.3.0 (w/ Anserini v1.3.0): November 1, 2025 [[Release Notes](release-notes/release-notes-v1.3.0.md)]
+ v1.2.0 (w/ Anserini v1.1.1): July 16, 2025 [[Release Notes](release-notes/release-notes-v1.2.0.md)]
+ v1.1.0 (w/ Anserini v1.1.1): July 4, 2025 [[Release Notes](release-notes/release-notes-v1.1.0.md)]
+ v1.0.0 (w/ Anserini v1.0.0): June 1, 2025 [[Release Notes](release-notes/release-notes-v1.0.0.md)]
+ v0.44.0 (w/ Anserini v0.39.0): January 20, 2025 [[Release Notes](release-notes/release-notes-v0.44.0.md)]
+ v0.43.0 (w/ Anserini v0.38.0): November 11, 2024 [[Release Notes](release-notes/release-notes-v0.43.0.md)]
+ v0.42.0 (w/ Anserini v0.38.0): November 8, 2024 [[Release Notes](release-notes/release-notes-v0.42.0.md)] [[Known Issues](release-notes/known-issues-v0.42.0.md)]
+ v0.41.0 (w/ Anserini v0.38.0): November 7, 2024 [[Release Notes](release-notes/release-notes-v0.41.0.md)] [[Known Issues](release-notes/known-issues-v0.41.0.md)]
+ v0.40.0 (w/ Anserini v0.38.0): October 28, 2024 [[Release Notes](release-notes/release-notes-v0.40.0.md)]
+ v0.39.0 (w/ Anserini v0.38.0): September 27, 2024 [[Release Notes](release-notes/release-notes-v0.39.0.md)]
+ v0.38.0 (w/ Anserini v0.38.0): September 11, 2024 [[Release Notes](release-notes/release-notes-v0.38.0.md)]
+ v0.37.0 (w/ Anserini v0.37.0): August 26, 2024 [[Release Notes](release-notes/release-notes-v0.37.0.md)]
+ v0.36.0 (w/ Anserini v0.36.1): June 17, 2024 [[Release Notes](release-notes/release-notes-v0.36.0.md)]
+ v0.35.0 (w/ Anserini v0.35.0): April 4, 2024 [[Release Notes](release-notes/release-notes-v0.35.0.md)]
+ v0.25.0 (w/ Anserini v0.25.0): March 31, 2024 [[Release Notes](release-notes/release-notes-v0.25.0.md)]
+ v0.24.0 (w/ Anserini v0.24.0): December 28, 2023 [[Release Notes](release-notes/release-notes-v0.24.0.md)]
+ v0.23.0 (w/ Anserini v0.23.0): November 17, 2023 [[Release Notes](release-notes/release-notes-v0.23.0.md)]
+ v0.22.1 (w/ Anserini v0.22.1): October 19, 2023 [[Release Notes](release-notes/release-notes-v0.22.1.md)]
+ v0.22.0 (w/ Anserini v0.22.0): August 31, 2023 [[Release Notes](release-notes/release-notes-v0.22.0.md)]
+ v0.21.0 (w/ Anserini v0.21.0): April 6, 2023 [[Release Notes](release-notes/release-notes-v0.21.0.md)]
+ v0.20.0 (w/ Anserini v0.20.0): February 1, 2023 [[Release Notes](release-notes/release-notes-v0.20.0.md)]
+ v0.19.2 (w/ Anserini v0.16.2): December 16, 2022 [[Release Notes](release-notes/release-notes-v0.19.2.md)]
+ v0.19.1 (w/ Anserini v0.16.1): November 12, 2022 [[Release Notes](release-notes/release-notes-v0.19.1.md)]
+ v0.19.0 (w/ Anserini v0.16.1): November 2, 2022 [[Release Notes](release-notes/release-notes-v0.19.0.md)] [[Known Issues](release-notes/known-issues-v0.19.0.md)]
+ v0.18.0 (w/ Anserini v0.15.0): September 26, 2022 [[Release Notes](release-notes/release-notes-v0.18.0.md)] (First release based on Lucene 9)
+ v0.17.1 (w/ Anserini v0.14.4): August 13, 2022 [[Release Notes](release-notes/release-notes-v0.17.1.md)] (Final release based on Lucene 8)
+ v0.17.0 (w/ Anserini v0.14.3): May 28, 2022 [[Release Notes](release-notes/release-notes-v0.17.0.md)]
+ v0.16.1 (w/ Anserini v0.14.3): May 12, 2022 [[Release Notes](release-notes/release-notes-v0.16.1.md)]
+ v0.16.0 (w/ Anserini v0.14.1): March 1, 2022 [[Release Notes](release-notes/release-notes-v0.16.0.md)]
+ v0.15.0 (w/ Anserini v0.14.0): January 21, 2022 [[Release Notes](release-notes/release-notes-v0.15.0.md)]
+ v0.14.0 (w/ Anserini v0.13.5): November 8, 2021 [[Release Notes](release-notes/release-notes-v0.14.0.md)]
+ v0.13.0 (w/ Anserini v0.13.1): July 3, 2021 [[Release Notes](release-notes/release-notes-v0.13.0.md)]
+ v0.12.0 (w/ Anserini v0.12.0): May 5, 2021 [[Release Notes](release-notes/release-notes-v0.12.0.md)]
+ v0.11.0.0: February 18, 2021 [[Release Notes](release-notes/release-notes-v0.11.0.0.md)]
+ v0.10.1.0: January 8, 2021 [[Release Notes](release-notes/release-notes-v0.10.1.0.md)]
+ v0.10.0.1: December 2, 2020 [[Release Notes](release-notes/release-notes-v0.10.0.1.md)]
+ v0.10.0.0: November 26, 2020 [[Release Notes](release-notes/release-notes-v0.10.0.0.md)]
+ v0.9.4.0: June 26, 2020 [[Release Notes](release-notes/release-notes-v0.9.4.0.md)]
+ v0.9.3.1: June 11, 2020 [[Release Notes](release-notes/release-notes-v0.9.3.1.md)]
+ v0.9.3.0: May 27, 2020 [[Release Notes](release-notes/release-notes-v0.9.3.0.md)]
+ v0.9.2.0: May 15, 2020 [[Release Notes](release-notes/release-notes-v0.9.2.0.md)]
+ v0.9.1.0: May 6, 2020 [[Release Notes](release-notes/release-notes-v0.9.1.0.md)]
+ v0.9.0.0: April 18, 2020 [[Release Notes](release-notes/release-notes-v0.9.0.0.md)]
+ v0.8.1.0: March 22, 2020 [[Release Notes](release-notes/release-notes-v0.8.1.0.md)]
+ v0.8.0.0: March 12, 2020 [[Release Notes](release-notes/release-notes-v0.8.0.0.md)]
+ v0.7.2.0: January 25, 2020 [[Release Notes](release-notes/release-notes-v0.7.2.0.md)]
+ v0.7.1.0: January 9, 2020 [[Release Notes](release-notes/release-notes-v0.7.1.0.md)]
+ v0.7.0.0: December 13, 2019 [[Release Notes](release-notes/release-notes-v0.7.0.0.md)]
+ v0.6.0.0: November 2, 2019

## 📜️ Historical Notes

❗ Anserini was upgraded from JDK 11 to JDK 21 at commit [`272565`](https://github.com/castorini/anserini/commit/39cecf6c257bae85f4e9f6ab02e0be101338c3cc) (2024/04/03), which corresponds to the release of v0.35.0.
Correspondingly, Pyserini was upgraded to JDK 21 at commit [`b2f677`](https://github.com/castorini/pyserini/commit/b2f677da46e1910c0fd95e5ff06070bc71075401) (2024/04/04).

⁉️ **Lucene 8 to Lucene 9 Transition.**
In 2022, Pyserini underwent a transition from Lucene 8 to Lucene 9.
Most of the prebuilt indexes have been rebuilt using Lucene 9, but there are a few still based on Lucene 8.

More details:

+ [PyPI v0.17.1](https://pypi.org/project/pyserini/0.17.1/) (commit [`33c87c`](https://github.com/castorini/pyserini/commit/33c87c982d543d65e0ba1b4c94ee865fd9a6040e), released 2022/08/13) is the last Pyserini release built on Lucene 8, based on [Anserini v0.14.4](https://github.com/castorini/anserini/releases/tag/anserini-0.14.4).
Thereafter, Anserini trunk was upgraded to Lucene 9.
+ [PyPI v0.18.0](https://pypi.org/project/pyserini/0.18.0/) (commit [`5fab14`](https://github.com/castorini/pyserini/commit/5fab143f64ed067ecf619c7d83ecd846aa494fbe), released 2022/09/26) is built on [Anserini v0.15.0](https://github.com/castorini/anserini/releases/tag/anserini-0.15.0), using Lucene 9.
Thereafter, Pyserini trunk advanced to Lucene 9.

Explanations:

+ **What's the impact?**
Indexes built with Lucene 8 are not fully compatible with Lucene 9 code (see [Anserini #1952](https://github.com/castorini/anserini/issues/1952)).
The workaround is to disable consistent tie-breaking, which happens automatically if a Lucene 8 index is detected by Pyserini.
However, Lucene 9 code running on Lucene 8 indexes will give slightly different results than Lucene 8 code running on Lucene 8 indexes.
Note that Lucene 8 code is _not_ able to read indexes built with Lucene 9.

+ **Why is this necessary?**
Although disruptive, an upgrade to Lucene 9 is necessary to take advantage of Lucene's HNSW indexes, which will increase the capabilities of Pyserini and open up the design space of dense/sparse hybrids.

With v0.11.0.0 and before, Pyserini versions adopted the convention of _X.Y.Z.W_, where _X.Y.Z_ tracks the version of Anserini, and _W_ is used to distinguish different releases on the Python end.
Starting with Anserini v0.12.0, Anserini and Pyserini versions have become decoupled.

Anserini is designed to work with JDK 11.
There was a JRE path change above JDK 9 that breaks pyjnius 1.2.0, as documented in [this issue](https://github.com/kivy/pyjnius/issues/304), also reported in Anserini [here](https://github.com/castorini/anserini/issues/832) and [here](https://github.com/castorini/anserini/issues/805).
This issue was fixed with pyjnius 1.2.1 (released December 2019).
The previous error was documented in [this notebook](https://github.com/castorini/anserini-notebooks/blob/master/pyjnius_demo.ipynb) and [this notebook](https://github.com/castorini/anserini-notebooks/blob/master/pyjnius_demo_jvm_issue_fix.ipynb) documents the fix.

</details>
