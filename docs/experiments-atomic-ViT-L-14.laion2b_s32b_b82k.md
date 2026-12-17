# Reproducing AToMiC retrieval with live queries

Pyserini encodes validation queries in batches and searches the existing AToMiC FAISS indexes.
The small and base conditions use `ViT-L-14.laion2b_s32b_b82k`.
The large conditions run all ten models listed in the [2CR report](https://castorini.github.io/pyserini/2cr/atomic.html).

Run the examples from the repository root in a Pyserini environment with FAISS.
Install the OpenCLIP dependency with `pip install -e '.[optional]'`.
Keep the standard GELU activation for `ViT-B-32.laion400m_e32` even if OpenCLIP warns about QuickGELU.
The original AToMiC text vectors for this model match GELU.

## Text to image

Start with the small validation index. The runner downloads the model, topics, index and qrels as needed.
It reports MRR@10, recall@10 and recall@1000 against the existing targets.

```bash
python -m pyserini.2cr.atomic --condition small-t2i --directory runs/ --print-commands
```

The 2CR runner uses the first visible CUDA device for live encoding when available and otherwise uses the CPU.
Pass `--device cpu` or `--device cuda:0` to select a device explicitly. FAISS search runs on the CPU.
CUDA runs use device-specific filenames such as `run.atomic.live.cuda0.*`.

The topic titles already contain the input used by the [AToMiC baseline](https://github.com/TREC-AToMiC/AToMiC/blob/main/examples/dense_retriever_baselines/encode.py).
The [converter](../scripts/atomic/convert_embeddings.py) joins `page_title`, `section_title`, `hierachy`, `context_section_description` and `context_page_description` in that order, separating fields and list elements with spaces.
The encoder tokenizes these titles directly, with a 77-token context, and L2-normalizes the projected vectors.

To run only ViT-L on a larger corpus, replace `validation` in the index name with `base` or `large` and use a fresh output file.

```bash
python -m pyserini.search.faiss \
  --topics atomic.validation.text.ViT-L-14.laion2b_s32b_b82k \
  --index atomic-v0.2.ViT-L-14.laion2b_s32b_b82k.image.validation \
  --encoder-class atomic --encoder ViT-L-14.laion2b_s32b_b82k \
  --batch-size 32 --threads 32 --hits 1000 --output run.t2i.txt
python -m pyserini.eval.trec_eval -c -m recip_rank -M 10 atomic.validation.t2i run.t2i.txt
python -m pyserini.eval.trec_eval -c -m recall.10,1000 atomic.validation.t2i run.t2i.txt
```

## Image to text

The registered image topics contain IDs. All models share the same 16,131 validation images.
Request access to [AToMiC Images v0.2](https://huggingface.co/datasets/TREC-AToMiC/AToMiC-Images-v0.2) and authenticate with Hugging Face using `hf auth login`.
Run live image-to-text from the repository root.

```bash
python -m pyserini.2cr.atomic --condition small-i2t --directory runs/ --print-commands
```

The first live image-to-text run prepares the shared query images if they are missing. This also happens before retrieval when running `--all`.
Preparation streams the training split of the roughly 174 GB dataset and saves the original bytes for matching image IDs.
If you already have a local copy of the Parquet shards, prepare the images with `python -m scripts.atomic.prepare_images --dataset /path/to/parquet/shards` before running the 2CR.
The manifest at `collections/atomic-images/topics.json` records the original IDs and absolute image paths. All live image-to-text conditions reuse it.
Keep the images in place. For direct FAISS runs, use that file with `--multimodal` and a text index such as `atomic-v0.2.1.ViT-L-14.laion2b_s32b_b82k.text.validation`.
All four model families resize the shorter edge of the image tensor with bicubic interpolation, take a square center crop and apply the checkpoint's normalization statistics.

## Compare with cached queries

Use a fresh run directory when checking inference. The runner reuses existing files.
Live outputs begin with `run.atomic.live.` and `--cached` uses the original `run.atomic.` filenames.
Cached image runs need no local images.

```bash
python -m pyserini.2cr.atomic --condition small-t2i --cached --directory runs/ --print-commands
python -m pyserini.2cr.atomic --all --dry-run --print-commands
python -m pyserini.2cr.atomic --all --directory runs/ --print-commands
```

The dry run prints expected scores without running retrieval. The full run searches all 24 model and corpus combinations.
[Compare live and cached vectors](../scripts/atomic/README.md#check-live-embeddings-against-the-cache) before changing any targets.
