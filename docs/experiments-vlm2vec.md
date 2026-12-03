# Pyserini: Reproducing MMEB leaderboard with Visual Document Retrieval tasks
This guide contains steps to run 22 visdoc tasks from the MMEB benchmark with `Alibaba-NLP/gme-Qwen2-VL-2B-Instruct` and `VLM2Vec/VLM2Vec-V2.0` multimodal VLMs.
The benchmark along with `VLM2Vec-V2.0` are introduced in the following paper:

Rui Meng and Ziyan Jiang and Ye Liu and Mingyi Su and Xinyi Yang and Yuepeng Fu and Can Qin and Zeyuan Chen and Ran Xu and Caiming Xiong and Yingbo Zhou and Wenhu Chen and Semih Yavuz. [VLM2Vec-V2: Advancing Multimodal Embedding for Videos, Images, and Visual Documents](https://arxiv.org/abs/2507.04590) _arXiv:2507.04590_

## Setup
You need to install vlm2vec-for-pyserini v0.3.0 or later (earlier versions pin `transformers` 4 and can't be installed alongside Pyserini):
```
pip install "vlm2vec-for-pyserini[flash]>=0.3.0"
```
The `[flash]` extra installs `flash-attn`, which is needed to reproduce the 2CR numbers exactly.
`flash-attn` builds from source unless a [prebuilt wheel](https://github.com/Dao-AILab/flash-attention/releases) matches your `torch`, CUDA and Python versions.
Without it (`pip install "vlm2vec-for-pyserini>=0.3.0"`), the models fall back to SDPA attention and scores may differ slightly.

## Data Preparation
1. Download the visdoc datasets
```bash
LOCAL_DIR="./MMEB-V2" # <--- change this to the desired local directory
PYSERINI_DATA_DIR="$LOCAL_DIR/visdoc-tasks/pyserini"
python -m vlm2vec_for_pyserini.pyserini_integration.download_visdoc --local-dir $LOCAL_DIR
```

2. Extract them
```bash
tar -zxf $LOCAL_DIR/visdoc-tasks/visdoc-tasks.data.tar.gz -C $LOCAL_DIR/visdoc-tasks
tar -zxf $LOCAL_DIR/visdoc-tasks/visdoc-tasks.images.tar.gz -C $LOCAL_DIR/visdoc-tasks
```

3. Process parquet files and store topics and qrels in Pyserini compatible formats. For images
`save_pyserini_data` will store them locally and save their path in the corpus.
```bash
VLM2VEC_PKG_DIR=$(python - <<'EOF'
import importlib.util
spec = importlib.util.find_spec("vlm2vec_for_pyserini")
print(spec.submodule_search_locations[0])
EOF
)

VISDOC_YAML="$VLM2VEC_PKG_DIR/pyserini_integration/visdoc.yaml"

python -m vlm2vec_for_pyserini.pyserini_integration.save_pyserini_data \
    --yaml_file $VISDOC_YAML \
    --data_basedir $LOCAL_DIR/visdoc-tasks \
    --output_dir $PYSERINI_DATA_DIR \
    --num_workers 4
```
## Encoding and indexing the Corpus
Encode document screenshots into dense vectors:

```bash
datasets=( 
    "ViDoRe_arxivqa"   
    "ViDoRe_docvqa"  
    "ViDoRe_infovqa"
    "ViDoRe_tabfquad"
    "ViDoRe_tatdqa"
    "ViDoRe_shiftproject"
    "ViDoRe_syntheticDocQA_artificial_intelligence"
    "ViDoRe_syntheticDocQA_energy"
    "ViDoRe_syntheticDocQA_government_reports"
    "ViDoRe_syntheticDocQA_healthcare_industry"
    "ViDoRe_esg_reports_human_labeled_v2"
    "ViDoRe_biomedical_lectures_v2_multilingual"
    "ViDoRe_economics_reports_v2_multilingual"
    "ViDoRe_esg_reports_v2_multilingual"
    "VisRAG_ArxivQA"
    "VisRAG_ChartQA"
    "VisRAG_MP-DocVQA"
    "VisRAG_SlideVQA"
    "VisRAG_InfoVQA"
    "VisRAG_PlotQA"
    "ViDoSeek-page"
    "MMLongBench-page"
)

declare -A models
models=(
    ["gme-Qwen2-VL-2B-Instruct"]="Alibaba-NLP/gme-Qwen2-VL-2B-Instruct"
    ["VLM2Vec-V2.0"]="VLM2Vec/VLM2Vec-V2.0"
)

declare -A dimensions
dimensions=(
    ["gme-Qwen2-VL-2B-Instruct"]=1536
    ["VLM2Vec-V2.0"]=1536
)

for model_name in "${!models[@]}"; do
    model_path=${models[$model_name]}
    echo "Encoding with model: $model_name"
    for dataset_name in "${datasets[@]}"; do
        echo "Processing dataset: $dataset_name with model: $model_name"
        python -m pyserini.encode \
          input   --corpus "$PYSERINI_DATA_DIR/corpus/mmeb_visdoc_${dataset_name}.jsonl" \
                  --fields corpus_id image_path \
                  --docid-field corpus_id \
          output  --embeddings "indexes/mmeb-visdoc-${dataset_name}.${model_name}" \
                  --to-faiss \
          encoder --encoder $model_path \
                  --encoder-class mmeb \
                  --fields corpus_id image_path \
                  --multimodal \
                  --pooling eos \
                  --batch-size 16 \
                  --l2-norm \
                  --fp16 \
                  --device cuda:0 \
                  --dimension ${dimensions[$model_name]}
    done
done

```

## Search
For VisRAG datasets the training split is used in MMEB and that is what we will use here as well.

```bash
for model_name in "${!models[@]}"; do
    model_path=${models[$model_name]}
    echo "Searching with model: $model_name"
    for dataset_name in "${datasets[@]}"; do
        echo "Searching queries of dataset: $dataset_name with model: $model_name"
        split=test
        if visrag in dataset_name.lower():
            split=train
        python -m pyserini.search.faiss \
            --encoder-class mmeb \
            --encoder $model_path \
            --topics-format raw_jsonl \
            --topics "tools/topics-and-qrels/topics.mmeb-visdoc-${dataset_name}.${split}.jsonl" \
            --index  "indexes/mmeb-visdoc-${dataset_name}.${model_name}" \
            --output "runs/run.mmeb-visdoc-${dataset_name}.${model_name}.txt" \
            --pooling eos \
            --fp16 \
            --l2-norm \
            --hits 1000 \
            --device cuda:0
    done
done
```

## Evaluation
`nDCG@5` is the metric used in the MMEB leaderboard and is what we use here for easior comparison.
```bash
for model_name in "${!models[@]}"; do
    model_path=${models[$model_name]}
    echo "Results for model: $model_name"
    printf "%-50s | %-10s\n" "Dataset" "nDCG@5"
    echo "-------------------------------------------------------------------"
    for dataset_name in "${datasets[@]}"; do
        split=test
        if [[ "$dataset_name" == *"VisRAG"* ]]; then
            split=train
        fi
        score=$(python -m pyserini.eval.trec_eval \
            -c -m ndcg_cut.5 \
            "tools/topics-and-qrels/qrels.mmeb-visdoc-${dataset_name}.${split}.txt" \
            "runs_v1/run.mmeb-visdoc-${dataset_name}.${model_name}.txt" | grep 'ndcg_cut_5' | awk '{print $3}')
        printf "%-50s | %-10s\n" "$dataset_name" "$score"
    done
    echo "-------------------------------------------------------------------"
    echo ""
done
```

Expected output:
Note: nDCG@5 differences of up to 0.15 are acceptable.
```

Results for model: gme-Qwen2-VL-2B-Instruct
Dataset                                            | nDCG@5    
-------------------------------------------------------------------
ViDoRe_arxivqa                                     | 0.8256    
ViDoRe_docvqa                                      | 0.5245    
ViDoRe_infovqa                                     | 0.9016    
ViDoRe_tabfquad                                    | 0.9374    
ViDoRe_tatdqa                                      | 0.6988    
ViDoRe_shiftproject                                | 0.8930    
ViDoRe_syntheticDocQA_artificial_intelligence      | 0.9715    
ViDoRe_syntheticDocQA_energy                       | 0.9191    
ViDoRe_syntheticDocQA_government_reports           | 0.9425    
ViDoRe_syntheticDocQA_healthcare_industry          | 0.9906    
ViDoRe_esg_reports_human_labeled_v2                | 0.5109    
ViDoRe_biomedical_lectures_v2_multilingual         | 0.5313    
ViDoRe_economics_reports_v2_multilingual           | 0.5193    
ViDoRe_esg_reports_v2_multilingual                 | 0.4818    
VisRAG_ArxivQA                                     | 0.8190    
VisRAG_ChartQA                                     | 0.8044    
VisRAG_MP-DocVQA                                   | 0.8473    
VisRAG_SlideVQA                                    | 0.9303    
VisRAG_InfoVQA                                     | 0.9134    
VisRAG_PlotQA                                      | 0.6430   
ViDoSeek-page                                      | 0.7939
MMLongBench-page                                   | 0.5143
-------------------------------------------------------------------

Results for model: VLM2Vec-V2.0
Dataset                                            | nDCG@5    
-------------------------------------------------------------------
ViDoRe_arxivqa                                     | 0.8005    
ViDoRe_docvqa                                      | 0.4494    
ViDoRe_infovqa                                     | 0.8409    
ViDoRe_tabfquad                                    | 0.8857    
ViDoRe_tatdqa                                      | 0.4394    
ViDoRe_shiftproject                                | 0.6014    
ViDoRe_syntheticDocQA_artificial_intelligence      | 0.8839    
ViDoRe_syntheticDocQA_energy                       | 0.8578    
ViDoRe_syntheticDocQA_government_reports           | 0.8493    
ViDoRe_syntheticDocQA_healthcare_industry          | 0.9200    
ViDoRe_esg_reports_human_labeled_v2                | 0.5326    
ViDoRe_biomedical_lectures_v2_multilingual         | 0.4721    
ViDoRe_economics_reports_v2_multilingual           | 0.4925    
ViDoRe_esg_reports_v2_multilingual                 | 0.3922    
VisRAG_ArxivQA                                     | 0.7654    
VisRAG_ChartQA                                     | 0.8430    
VisRAG_MP-DocVQA                                   | 0.7121    
VisRAG_SlideVQA                                    | 0.9172    
VisRAG_InfoVQA                                     | 0.8533    
VisRAG_PlotQA                                      | 0.6621    
ViDoSeek-page                                      | 0.8013
MMLongBench-page                                   | 0.4427
-------------------------------------------------------------------
```
## Reproduction Log[*](reproducibility.md)

+ Results reproduced by [@zdann15](https://github.com/zdann15) on 2026-12-02 (commit [`fbfe965`](https://github.com/castorini/pyserini/commit/fbfe965fce10960029c7c616165c657704b63050)), via the MMEB 2CR on an NVIDIA RTX A6000
