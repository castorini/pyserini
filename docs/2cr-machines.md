# 2CR Machines

## CPU Machine

Our main CPU machine is `linux.cs`, as part of the University of Waterloo School of Computer Science General Use Linux Environment.
The hostname is actually an alias to two physical machines:

+ `ubuntu2404-102`: AMD EPYC 9554 Processor
+ `ubuntu2404-104`: AMD EPYC 9754 Processor

The current list of 2CRs pinned to these machines is [listed here](../scripts/jobs.2crs-cpu.txt).
This command will run all of them:

```bash
nohup python scripts/run_jobs_with_load.py \
 --file scripts/jobs.2crs-cpu.txt \
 --load 16 --sleep 300 --max-concurrent 3 >& jobs.2crs-cpu.log &
```

We are currently using Conda environment `pyserini-dev11`, created 2026/11/14, with the following install recipe:

```bash
conda deactivate
conda env list
conda create -n pyserini-dev11 python=3.12 -y
conda activate pyserini-dev11

conda install -c conda-forge openjdk=21 maven -y
conda install -c conda-forge pytorch -y

# from https://github.com/facebookresearch/faiss/blob/main/INSTALL.md
conda install -c pytorch -c conda-forge faiss-cpu=1.16.0 -y

pip install -e '.[optional]'

pip install git+https://github.com/openai/CLIP.git
```

Instructions for cleaning up and removing the environment, if needed:

```bash
conda deactivate
conda env list
conda env remove --name pyserini-dev11 -y
```

Key libraries:

```bash
$ pip list | egrep '(transformers|torch|sentencepiece|faiss|onnxruntime|pyjnius)\s'
faiss                     1.16.0
onnxruntime               1.32.0
pyjnius                   1.9.0
sentencepiece             0.2.3
torch                     2.15.0
transformers              5.23.0
```

These are the OpenMP and BLAS settings for Faiss:

```bash
$ python - <<'PY'
import faiss
from pprint import pprint
from threadpoolctl import threadpool_info

print("Faiss version:", faiss.__version__)
print("Faiss compile options:", faiss.get_compile_options())
print("Faiss OpenMP max threads:", faiss.omp_get_max_threads())
pprint(threadpool_info())
PY
Faiss version: 1.16.0
Faiss compile options: OPTIMIZE AVX512 
Faiss OpenMP max threads: 64
[{'filepath': '/u4/jimmylin/.conda/envs/pyserini-dev11/lib/libomp.so',
  'internal_api': 'openmp',
  'num_threads': 64,
  'prefix': 'libomp',
  'user_api': 'openmp',
  'version': None},
 {'architecture': 'Cooperlake',
  'filepath': '/u4/jimmylin/.conda/envs/pyserini-dev11/lib/libopenblasp-r0.3.34.so',
  'internal_api': 'openblas',
  'num_threads': 64,
  'prefix': 'libopenblas',
  'threading_layer': 'openmp',
  'user_api': 'blas',
  'version': '0.3.34'}]
```

## GPU Machine

Our main GPU machine is called `chimera`, with an NVIDIA GeForce RTX 4090.

The current list of 2CRs pinned to these machines is [listed here](../scripts/jobs.2crs-gpu.txt).
This command will run all of them:

```bash
nohup python scripts/run_jobs_with_load.py \
 --file scripts/jobs.2crs-gpu.txt \
 --load 16 --sleep 300 --max-concurrent 1 >& jobs.2crs-gpu.log &
```

We are currently using Conda environment `pyserini-dev03`, created 2026/12/04, with the following install recipe:

```bash
conda deactivate
conda env list
conda create -n pyserini-dev03 python=3.12 -y
conda activate pyserini-dev03

conda install -c conda-forge openjdk=21 maven -y

# from https://github.com/facebookresearch/faiss/blob/main/INSTALL.md
conda install -c pytorch -c nvidia -c conda-forge faiss-gpu=1.16.0 -y

pip install torch torchvision
pip install -e '.[optional]'

pip install git+https://github.com/openai/CLIP.git
```

Instructions for cleaning up and removing the environment, if needed:

```bash
conda deactivate
conda env list
conda env remove --name pyserini-dev03 -y
```

Key libraries:

```bash
$ pip list | egrep '(numpy|pyjnius|transformers|torch|sentencepiece|faiss|onnxruntime|attn|pyserini)\s'
faiss                                    1.16.0
numpy                                    2.5.5
onnxruntime                              1.32.0
pyjnius                                  1.9.0
pyserini                                 2.5.0      /chimera-pool/scratch/jimmylin/pyserini
sentencepiece                            0.2.3
torch                                    2.15.0
transformers                             5.26.0
uniir_for_pyserini                       0.1.4
vlm2vec_for_pyserini                     0.3.0
```
