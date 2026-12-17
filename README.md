# Pyserini <img src="docs/pyserini-logo.png" width="300" />

[![PyPI](https://img.shields.io/pypi/v/pyserini?color=brightgreen)](https://pypi.org/project/pyserini/)
[![PyPI Downloads](https://static.pepy.tech/badge/pyserini)](https://pepy.tech/projects/pyserini)
[![PyPI Downloads](https://static.pepy.tech/badge/pyserini/week)](https://pepy.tech/projects/pyserini)
[![Maven Central](https://img.shields.io/maven-central/v/io.anserini/anserini?color=brightgreen)](https://search.maven.org/search?q=a:anserini)
[![Generic badge](https://img.shields.io/badge/Lucene-v10.5.0-brightgreen.svg)](https://archive.apache.org/dist/lucene/java/10.5.0/)
[![LICENSE](https://img.shields.io/badge/license-Apache-blue.svg?style=flat)](https://www.apache.org/licenses/LICENSE-2.0)

Pyserini is a Python toolkit for reproducible information retrieval research with sparse and dense representations.
Retrieval using sparse representations is provided via integration with our group's [Anserini](http://anserini.io/) IR toolkit, which is built on Lucene.
Retrieval using dense representations is provided via integration with Facebook's [Faiss](https://github.com/facebookresearch/faiss) library.

Pyserini is primarily designed to provide effective, reproducible, and easy-to-use first-stage retrieval in a multi-stage ranking architecture.
Our toolkit is self-contained as a standard Python package and comes with queries, relevance judgments, [prebuilt indexes](docs/prebuilt-indexes.md), and evaluation scripts for many commonly used IR test collections.
With Pyserini, it's easy to reproduce runs on a number of standard IR test collections!

For additional details, [our paper](https://dl.acm.org/doi/10.1145/3404835.3463238) in SIGIR 2021 provides a nice overview.

✨ Pyserini provides a [REST API](docs/usage-rest.md) as well as an [MCP server](docs/usage-mcp.md)!

✨ Guide to working with the [MS MARCO 2.1 Document Corpus](docs/experiments-msmarco-v2.1.md) for TREC RAG Tracks.

## 🎬 Installation

Pyserini is built on Python 3.12 (newer versions might work, but YMMV) and Java 21 (due to its dependency on [Anserini](http://anserini.io/)).
We recommend installing the JVM, [PyTorch](https://pytorch.org/), and [Faiss](https://github.com/facebookresearch/faiss) (only if needed) separately before installing Pyserini.
For example, in an already-activated Conda environment (but see [our installation guide](./docs/installation.md) for details):

```bash
conda install -c conda-forge openjdk=21 maven -y
conda install -c conda-forge faiss-cpu -y  # optional; see installation guide for variations
conda install -c conda-forge pytorch -y    # see installation guide for variations
```

Then, install Pyserini from PyPI (using either `pip` or `uv`):

```bash
pip install pyserini
```

Multimodal support (e.g., image search) is provided in the `optional` extra.
If you need it:

```bash
pip install 'pyserini[optional]'
pip install git+https://github.com/openai/CLIP.git
```

The software ecosystem is rapidly evolving and one potential source of frustration is incompatibilities among different versions of the underlying dependencies.
To help, we provide recipes in [our detailed installation guide](./docs/installation.md).
As specific examples, we provide details of the exact installation used [on our CI/CD machines for 2CRs](docs/2cr-machines.md).

If you're planning on just _using_ Pyserini, the above instructions should work fine.
However, if you're planning on contributing to the codebase or want to use not-yet-released features, you'll need a [development installation](./docs/installation.md#development-installation).

## ⚗️ Reproducibility

With Pyserini, it's easy to [reproduce](docs/reproducibility.md) runs on a number of standard IR test collections!
We provide a number of [prebuilt indexes](docs/prebuilt-indexes.md) that directly support reproducibility "out of the box".
In the paper [Building a Culture of Reproducibility in Academic Research](https://arxiv.org/abs/2212.13534), we introduced "two-click reproductions" that allow anyone to reproduce experimental runs with only two clicks (i.e., copy and paste).

We pin reference metrics (stored in [YAML config files](pyserini/2cr/)) to [our CI/CD machines for 2CRs](docs/2cr-machines.md), split between CPU and GPU.
You should be able to reproduce results that are quite close, although there may be small differences due to variability in system configurations.

### CPU Runs

+ [MS MARCO V1 Passage](https://castorini.github.io/pyserini/2cr/msmarco-v1-passage.html)
+ [MS MARCO V1 Document](https://castorini.github.io/pyserini/2cr/msmarco-v1-doc.html)
+ [MS MARCO V2 Passage](https://castorini.github.io/pyserini/2cr/msmarco-v2-passage.html)
+ [MS MARCO V2 Document](https://castorini.github.io/pyserini/2cr/msmarco-v2-doc.html)
+ [MS MARCO V2.1 Segmented Document](https://castorini.github.io/pyserini/2cr/msmarco-v2.1-doc-segmented.html)
+ [MS MARCO V2.1 Document](https://castorini.github.io/pyserini/2cr/msmarco-v2.1-doc.html)
+ [BEIR](https://castorini.github.io/pyserini/2cr/beir.html)
+ [Open-Domain Question Answering](https://castorini.github.io/pyserini/2cr/odqa.html)
+ [MIRACL](https://castorini.github.io/pyserini/2cr/miracl.html)
+ [Mr.TyDi](https://castorini.github.io/pyserini/2cr/mrtydi.html)
+ [CIRAL](https://castorini.github.io/pyserini/2cr/ciral.html)

### GPU Runs

+ [AToMic](https://castorini.github.io/pyserini/2cr/atomic.html)
+ [BRIGHT](https://castorini.github.io/pyserini/2cr/bright.html)
+ [DSE](https://castorini.github.io/pyserini/2cr/dse.html)
+ [mBEIR](https://castorini.github.io/pyserini/2cr/mbeir.html)
+ [MMEB](https://castorini.github.io/pyserini/2cr/mmeb.html)

## 📃 Additional Documentation

Follow [this link](docs/additional-docs.md) for additional documentation.

## ✨ References

If you use Pyserini, please cite the following paper:

```
@INPROCEEDINGS{Lin_etal_SIGIR2021_Pyserini,
   author = "Jimmy Lin and Xueguang Ma and Sheng-Chieh Lin and Jheng-Hong Yang and Ronak Pradeep and Rodrigo Nogueira",
   title = "{Pyserini}: A {Python} Toolkit for Reproducible Information Retrieval Research with Sparse and Dense Representations",
   booktitle = "Proceedings of the 44th Annual International ACM SIGIR Conference on Research and Development in Information Retrieval (SIGIR 2021)",
   year = 2021,
   pages = "2356--2362",
}
```

## 🙏 Acknowledgments

This research is primarily supported in part by the Natural Sciences and Engineering Research Council (NSERC) of Canada.
