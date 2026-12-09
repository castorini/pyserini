# Pyserini: SPARSEUP-v2 on MS MARCO V1 Passage Ranking

This page describes MS MARCO V1 passage retrieval with [Linkup's SPARSEUP-v2](https://huggingface.co/Linkup-Platform/linkup-sparseup-embed-v2), using the dev subset and TREC Deep Learning 2019 and 2020 queries. SPARSEUP-v2 represents queries and documents as sparse vocabulary vectors. Pyserini converts their weights to integer impacts for Lucene retrieval.

## Prerequisites

| Dependency   | Tested version | Used for                        |
| ------------ | -------------- | ------------------------------- |
| Python       | 3.13.9         | Pyserini                        |
| PyTorch      | 2.11.0+cu128   | Query inference                 |
| Transformers | 5.3.0          | Loading and running SPARSEUP-v2 |
| Java         | 21             | Lucene search and evaluation    |
| Anserini     | 2.4.0          | Lucene index and impact search  |

## Prebuilt Index

> These experiments use a prebuilt index; no document encoding or indexing is required.

Use `--index msmarco-v1-passage.sparseup-v2` to automatically download, verify, unpack, and cache the index from the public [Castorini MS MARCO V1 repository](https://huggingface.co/datasets/castorini/prebuilt-indexes-msmarco-v1/tree/main/passage/original/lucene-inverted/sparseup-v2).
Subsequent searches reuse the cached index.

The index contains **8,841,823 passages**.
The archive is 2.9 GB, with MD5 checksum `558e8b1611f34fe13dc32babf486ec64`.
Allow additional disk space for extraction.

The document vectors were generated from the MS MARCO V1 passage corpus using [Linkup's SPARSEUP-v2 checkpoint](https://huggingface.co/Linkup-Platform/linkup-sparseup-embed-v2/tree/7165075edb8c7e5e6d1125aa8a6a753d3c50c5d8). We used native BF16 inference, the model's default document prompt and length limit, and no additional top-k pruning.
As described in the [index README](https://huggingface.co/datasets/castorini/prebuilt-indexes-msmarco-v1/blob/main/passage/original/lucene-inverted/sparseup-v2/README.md), construction mapped each dimension to a Lucene term of the form `v<dimension>`, converted weights to integer impacts, and discarded zero impacts.

## Retrieval with PyTorch

Run from the repository root with a compatible Python environment activated:

```bash
mkdir -p runs
for topics in msmarco-v1-passage.dev dl19-passage dl20-passage; do
  python -m pyserini.search.lucene \
    --index msmarco-v1-passage.sparseup-v2 \
    --impact \
    --encoder Linkup-Platform/linkup-sparseup-embed-v2 \
    --threads 16 --batch-size 128 \
    --topics "$topics" \
    --hits 1000 \
    --output "runs/run.${topics}.sparseup-v2.trec"
done
```

`--impact` selects impact scoring. The model supplies the query prompt automatically; do not prepend it manually.
Pyserini converts query weights to integer impacts using the same mapping as the index.

## Evaluation

Dev uses MRR@10 and Recall@1000 with relevance threshold 1. DL19 and DL20 use MAP@1000 and Recall@1000 with relevance threshold 2, and nDCG@10 with the original graded judgments:

```bash
python -m pyserini.eval.trec_eval -c -M 10 -m recip_rank \
  msmarco-v1-passage.dev runs/run.msmarco-v1-passage.dev.sparseup-v2.trec
python -m pyserini.eval.trec_eval -c -m recall.1000 \
  msmarco-v1-passage.dev runs/run.msmarco-v1-passage.dev.sparseup-v2.trec

for topics in dl19-passage dl20-passage; do
  python -m pyserini.eval.trec_eval -c -m ndcg_cut.10 \
    "$topics" "runs/run.${topics}.sparseup-v2.trec"
  python -m pyserini.eval.trec_eval -c -l 2 -M 1000 -m map -m recall.1000 \
    "$topics" "runs/run.${topics}.sparseup-v2.trec"
done
```

The dev subset has **6,980 queries**. DL19 and DL20 have **43** and **54** judged queries, respectively.
Their topic aliases can include additional unjudged queries; `-c` evaluates over the qrels query set.

### Current reproduction conditions

The [MS MARCO YAML](../pyserini/2cr/msmarco-v1-passage.yaml) and [HTML summary](2cr/msmarco-v1-passage.html) include a `sparseup-v2` condition covering dev, DL19, and DL20.

| Backend | Dev MRR@10 | Dev R@1000 | DL19 MAP@1000 | DL19 nDCG@10 | DL19 R@1000 | DL20 MAP@1000 | DL20 nDCG@10 | DL20 R@1000 |
| ------- | ---------: | ---------: | ------------: | -----------: | ----------: | ------------: | -----------: | ----------: |
| PyTorch |     0.3943 |     0.9880 |        0.4835 |       0.7289 |      0.8898 |        0.5196 |       0.7405 |      0.8753 |

Neural inference can vary across hardware and runtime versions. See the [reproducibility notes](reproducibility.md).

Run the condition with the MS MARCO reproduction driver:

```bash
python -m pyserini.2cr.msmarco --collection v1-passage \
  --condition sparseup-v2 --directory runs --print-commands
```
