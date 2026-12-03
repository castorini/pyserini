# Pyserini: Evaluating M-BEIR Dataset with UniIR Models

This guide contains instructions for running baselines on the CIRR dataset (one of the M-BEIR datasets) and document test collections with UniIR ClipSF model from the following paper:

> Cong Wei, Yang Chen, Haonan Chen, Hexiang Hu, Ge Zhang, Jie Fu, Alan Ritter, and Wenhu Chen. [UniIR : Training and Benchmarking Universal Multimodal Information Retrievers](https://arxiv.org/abs/2106.14807) _arXiv:2311.17136_.

## Data Prep
 
First, download the CIRR dataset from [here](https://huggingface.co/datasets/TIGER-Lab/M-BEIR/blob/main/cand_pool/local/mbeir_cirr_task7_cand_pool.jsonl) to the `collections/m-beir/CIRR` folder inside pyserini.

```bash
mkdir -p collections/m-beir/CIRR
wget -O collections/m-beir/CIRR/mbeir_cirr_task7_cand_pool.jsonl \
  "https://huggingface.co/datasets/TIGER-Lab/M-BEIR/resolve/main/cand_pool/local/mbeir_cirr_task7_cand_pool.jsonl"
```

Then, download the 4 parts of the image dataset from [here](https://huggingface.co/datasets/TIGER-Lab/M-BEIR/tree/main), merge them into 1 tar.gz file and extract it by following the specified [instructions](https://huggingface.co/datasets/TIGER-Lab/M-BEIR/blob/main/README.md#downloading-the-m-beir-dataset). Make sure the extracted folder is in the same directory as the mbeir_cirr_task7_cand_pool.jsonl file.

Finally, download the [topics](https://huggingface.co/datasets/TIGER-Lab/M-BEIR/blob/main/query/test/mbeir_cirr_task7_test.jsonl) file and the [qrels](https://huggingface.co/datasets/TIGER-Lab/M-BEIR/blob/main/qrels/test/mbeir_cirr_task7_test_qrels.txt) file to the same directory as well.

```bash
wget -O collections/m-beir/CIRR/mbeir_cirr_task7_test_topics.jsonl \
    "https://huggingface.co/datasets/TIGER-Lab/M-BEIR/resolve/main/query/test/mbeir_cirr_task7_test.jsonl"
wget -O collections/m-beir/CIRR/mbeir_cirr_task7_test_qrels.txt \
    "https://huggingface.co/datasets/TIGER-Lab/M-BEIR/resolve/main/qrels/test/mbeir_cirr_task7_test_qrels.txt"
```

**Downloading and running the full M-BEIR dataset:**
Run `python scripts/m-beir/download_all_datasets` and then run `./scripts/m-beir/fix_qrels`

IMPORTANT: To run the script, male sure `huggingface_hub` is installed and make sure the extracted images folder is in the same directory as the rest of the datasets files.

## Passage Collection

To run UniIR models, you must first make sure you have properly set up pyserini, follow the installation guide's optional section if you haven't.

To encode the corpus, use the following commands for local and global (union) candidates:

### Local
```bash
python -m pyserini.encode \
    input --corpus collections/m-beir/CIRR/mbeir_cirr_task7_cand_pool.jsonl \
            --fields img_path modality txt did \
            --docid-field did \
    output --embeddings ./indexes/m-beir-cirr_task7.clip-sf-large \
            --to-faiss \
    encoder --encoder clip_sf_large \
            --encoder-class uniir \
            --device cuda:0 \
            --fp16 \
            --multimodal \
            --batch-size 512 \
            --l2-norm \
            --fields img_path modality txt did

```

### Global
```bash
for i in {0..49}; do
    python -m pyserini.encode \
        input --corpus collections/m-beir/mbeir_union_test_cand_pool.jsonl \
                --fields img_path modality txt did \
                --docid-field did \
                --shard-id $i \
                --shard-num 50 \
        output  --embeddings ./indexes/m-beir-union_test.clip-sf-large.${i} \
                --to-faiss \
        encoder --encoder clip_sf_large \
                --encoder-class uniir \
                --device cuda:0 \
                --fp16 \
                --multimodal \
                --batch-size 512 \
                --l2-norm \
                --fields img_path modality txt did
done

python -m pyserini.index.merge_faiss_indexes \
    --prefix indexes/m-beir-union_test.clip-sf-large. \
    --shard-num 50
```

## Search

### Local Candidates
```bash
python -m pyserini.search.faiss \
    --encoder-class uniir \
    --encoder clip_sf_large \
    --index  indexes/m-beir-cirr_task7.clip-sf-large \
    --topics-format mbeir \
    --topics collections/m-beir/CIRR/mbeir_cirr_task7_test_topics.jsonl \
    --output-format trec \
    --output runs/run.m-beir-cirr_task7.local.clip-sf-large.txt \
    --hits 100 \
    --fp16 \
    --batch-size 128 \
    --device cuda:0 \
    --faiss-device cuda:0 \
    --threads 16 # Adjust based on your hardware.
```

### Global Candidates
```bash
python -m pyserini.search.faiss \
    --encoder-class uniir \
    --encoder clip_sf_large \
    --index  indexes/m-beir-union_test.clip-sf-large.full \
    --topics-format mbeir \
    --topics collections/m-beir/CIRR/mbeir_cirr_task7_test_topics.jsonl \
    --output-format trec \
    --output runs/run.m-beir-cirr_task7.global.clip-sf-large.txt \
    --hits 100 \
    --fp16 \
    --batch-size 128 \
    --device cuda:0 \
    --faiss-device cuda:0 \
    --threads 16 # Adjust based on your hardware.
```

The default M-BEIR query instructions will be used for search which is downloadable from [here](https://huggingface.co/datasets/castorini/prebuilt-indexes-m-beir/blob/main/mbeir_query_images_and_instructions.tar.gz)
For custom queries you can download the tar file, extract the query instructions in tsv format, and modify it as needed and create a yaml file like this:

```bash
wget -O collections/m-beir/mbeir_query_images_and_instructions.tar.gz \
"https://huggingface.co/datasets/castorini/prebuilt-indexes-m-beir/blob/main/mbeir_query_images_and_instructions.tar.gz"

tar -xzvf collections/m-beir/mbeir_query_images_and_instructions.tar.gz
```

```yaml
instruction_file: collections/m-beir/query_instructions.tsv
candidate_modality: image
dataset_id: 8 # the id for CIRR is 8
randomize_instructions: False # When False, always gets the first available instruction for each query. Set it to true if you want to use instructions at the random indexes.
```
Finally you need to pass the yaml file as `--instruction-config`

## Evaluation

First we will need to fix the qrels file to proper TREC format so it is compatible with pyserini's trec_eval:

```bash
cut -d' ' -f1-4 collections/m-beir/CIRR/mbeir_cirr_task7_test_qrels.txt \
    > collections/m-beir/CIRR/mbeir_cirr_task7_test_qrels_fixed.txt
```
Use Pyserini's trec_eval for evaluation
_Local_ 
```bash
python -m pyserini.eval.trec_eval -c -m recall.5 collections/m-beir/CIRR/mbeir_cirr_task7_test_qrels_fixed.txt runs/run.m-beir-cirr_task7.local.clip-sf-large.txt
```

Results:
recall_5           	all	0.4536

_Global_

```bash
python -m pyserini.eval.trec_eval -c -m recall.5 collections/m-beir/CIRR/mbeir_cirr_task7_test_qrels_fixed.txt runs/run.m-beir-cirr_task7.global.clip-sf-large.txt

Results:
recall_5           	all	0.4387
```


## Reproduction Log[*](reproducibility.md)

+ Results reproduced by [@zdann15](https://github.com/zdann15) on 2026-12-03 (commit [`fbfe965`](https://github.com/castorini/pyserini/commit/fbfe965fce10960029c7c616165c657704b63050)), via the M-BEIR 2CR on NVIDIA RTX A6000s; GPU scores differ from the CPU reference by at most 0.0010
