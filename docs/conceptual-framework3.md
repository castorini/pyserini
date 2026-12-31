# Pyserini: A Deeper Dive into Learned Sparse Representations

In a [previous guide](conceptual-framework2.md), we introduced a conceptual framework for a representational approach to information retrieval that integrates dense and sparse representations into the same underlying (bi-encoder) architecture.
This guide offers a deeper dive with learned sparse retrieval, where we use SPLADE-v3, a learned sparse model to encode the corpus into sparse vectors, index them into retrieval system with inverted index, and finally perform retrieval and evaluation.

If you're a Waterloo student traversing the [onboarding path](https://github.com/lintool/guide/blob/master/ura.md) (which [starts here](https://github.com/castorini/anserini/blob/master/docs/start-here.md)),
make sure you've first done the previous step, [a deeper dive into dense and sparse representations](conceptual-framework2.md).
In general, don't try to rush through this guide by just blindly copying and pasting commands into a shell;
that's what I call [cargo culting](https://en.wikipedia.org/wiki/Cargo_cult_programming).
Instead, really try to understand what's going on.

Following the onboarding path, this lesson does **not** introduce any new concepts.
Rather, the focus is to solidify previously introduced concepts and to connect the bi-encoder architecture to implementations in Pyserini.
Informally, we're "peeling back the covers".

**Learning outcomes** for this guide, building on previous steps in the onboarding path, are as follows:

1. Be able to encode a corpus into its sparse vector representations with SPLADE-v3.
2. Be able to index them into a retrieval system using Lucene inverted index.
3. Be able to compute query-document scores (i.e., retrieval scores) with pyserini for SPLADE retrieval.
4. Be able to perform retrieval with pyserini given a query.

## Recap

As a recap from [here](conceptual-framework.md), this is the "core retrieval" problem that we're trying to solve:

> Given an information need expressed as a query _q_, the text retrieval task is to return a ranked list of _k_ texts {_d<sub>1</sub>_, _d<sub>2</sub>_ ... _d<sub>k</sub>_} from an arbitrarily large but finite collection
of texts _C_ = {_d<sub>i</sub>_} that maximizes a metric of interest, for example, nDCG, AP, etc.

And this is the bi-encoder architecture for tackling the above challenge:

<img src="images/architecture-biencoder.png" width="400" />

It's all about representations!
BM25 generates bag-of-words sparse lexical vectors where the terms are assigned BM25 weights in an unsupervised manner.
Contriever and BGE-base, which are examples of dense retrieval models, use transformer-based encoders, trained on large amounts of supervised data, that generate _dense_ vectors.

## Learned Sparse Retrieval Models

Now, we're going to basically do the same thing, but with SPLADE-v3 instead of BM25.
A learned sparse model, such as **SPLADE-v3**, extends traditional bag-of-words models like BM25 by incorporating machine learning to optimize term weights and representations. While BM25 relies on fixed, rule-based scoring (e.g., term frequency and inverse document frequency), learned sparse models use neural networks to predict the importance of terms in a query or document, often producing sparse vectors where only the most relevant terms have non-zero weights. This allows learned sparse models to capture semantic relationships and context better than BoW models, which treat terms independently. However, both approaches result in sparse representations, making them efficient for retrieval tasks.

Start by creating the directories where we will store the encoded documents:

```bash
mkdir encode
cd encode
mkdir nfcorpus.splade-v3
cd ..
```

We can then setup to use SPLADE-v3:
First, we need to request access to SPLADE-v3 model on Hugging Face since it is gated:

1. Create an account for Hugging Face: https://huggingface.co/join
2. Go to the model page on Hugging Face: [Splade-v3](https://huggingface.co/naver/splade-v3)
3. Click the "Log In" button.

Next, we need to authenticate with Hugging Face:
If you don’t already have the Hugging Face CLI installed, install it using:

```bash
pip install huggingface_hub
```

Run the following command to log in to your Hugging Face account:

```bash
hf auth login
```

You’ll be prompted to enter your Hugging Face API token. You can generate a token from your Hugging Face account settings:

1. Go to https://huggingface.co/settings/tokens.
2. Click **"New token"** to generate a token.
3. For your token's permissions, give “Read access to contents of all public gated repos you can access”.
4. Copy the token and paste it into the terminal when prompted.

We are now all set to use SPLADE-v3 model!

Start by running the following command to encode the corpus into sparse vector representations.

```bash
python -m pyserini.encode \
  input --corpus collections/nfcorpus/corpus.jsonl \
        --fields title text \
  output --embeddings encode/nfcorpus.splade-v3 \
  encoder --encoder naver/splade-v3 \
          --encoder-class splade \
          --fields title text \
          --max-length 512 \
          --device cpu
```

Use `--device cuda` for faster encoding if you have a CUDA-enabled GPU.

This command uses the default batch size of 64, which needs roughly 10 GB of RAM.
If the process exits with nothing but `Killed`, that was the kernel's out-of-memory killer: add `--batch-size 8` to the `encoder` arguments.
Encoding then takes about 27 minutes on a 12-core CPU, and the nDCG@10 score below is unchanged.

Next, we will index the encoded corpus using inverted index into a retrieval system.

```bash
python -m pyserini.index.lucene \
  --collection JsonVectorCollection \
  --input encode/nfcorpus.splade-v3 \
  --index indexes/nfcorpus.splade-v3 \
  --generator DefaultLuceneDocumentGenerator \
  --threads 4 \
  --impact \
  --pretokenized
```

Here, we used pretokenized flag as splade already split the text into tokens (words and subwords) in the sparse vector.

Perform retrieval:

```bash
python -m pyserini.search.lucene \
  --index indexes/nfcorpus.splade-v3 \
  --topics collections/nfcorpus/queries.tsv \
  --output runs/run.splade.txt \
  --hits 1000 \
  --encoder naver/splade-v3 \
  --remove-query \
  --output-format trec \
  --impact \
  --threads 4
```

The runs will be stored in `runs/run.splade.txt`.

And evaluate the retrieval run:

```bash
python -m pyserini.eval.trec_eval \
  -c -m ndcg_cut.10 collections/nfcorpus/qrels/test.qrels \
  runs/run.splade.txt
```

The expected results are:

```text
ndcg_cut_10           	all	0.3624
```

We can also perform retrieval interactively:

```python
import torch
from pyserini.search.lucene import LuceneImpactSearcher
from pyserini.encode import SpladeQueryEncoder

encoder = SpladeQueryEncoder(model_name_or_path="naver/splade-v3", device='cuda' if torch.cuda.is_available() else 'cpu')
searcher = LuceneImpactSearcher('indexes/nfcorpus.splade-v3', query_encoder=encoder)
hits = searcher.search('How to Help Prevent Abdominal Aortic Aneurysms')

for i in range(0, 10):
    print(f'{i+1:2} {hits[i].docid:7} {hits[i].score:.6f}')
```

The results should be as follows:

```text
 1 MED-4555 51131.000000
 2 MED-4423 36854.000000
 3 MED-3180 30411.000000
 4 MED-1679 30396.000000
 5 MED-3253 29326.000000
 6 MED-2007 28814.000000
 7 MED-1395 28016.000000
 8 MED-5300 27989.000000
 9 MED-4030 27699.000000
10 MED-1194 27588.000000
```

To recap, what's the point for this exercise?

+ We see that a machine learning model can also be applied to generate sparse vectors.
+ You now know how to reconstruct the document vector representations.
+ You now know how to encode a query into a query vector.

Okay, that's it for this lesson.

Before you move on, however, add an entry in the "Reproduction Log" at the bottom of this page:

+ Follow the same format as the existing entries: make sure you use a commit id that's on the main trunk of Pyserini. Use its 7-hexadecimal prefix for the link anchor text (but the URL should contain the full commit hash).
+ Provide some details about your setup in the description of your pull request (e.g., operating system, environment and configuration, etc.).
+ Provide some indication of success (e.g., everything worked) or document issues you encountered.
+ Confirm that your new entry is chronologically sorted.
+ Include additional edits in the pull request if you think this exercise can be improved (e.g., you caught a typo or think a clarification is warranted).

Do not send a separate pull request for each exercise in the onboarding path; instead, send a single pull request for all edits to the Pyserini repository.
If you have any questions, look at previous pull requests for examples.

## Reproduction Log[*](reproducibility.md)

+ Results reproduced by [@JJGreen0](https://github.com/JJGreen0) on 2025-02-16 (commit [`f7ed14d`](https://github.com/castorini/pyserini/commit/f7ed14d145746224be2e09b4046e9140237360ab))
+ Results reproduced by [@lilyjge](https://github.com/lilyjge) on 2025-04-22 (commit [`ba896e2`](https://github.com/castorini/pyserini/commit/ba896e217949208fbca88a10708bfad68bfa888f))
+ Results reproduced by [@ricky42613](https://github.com/ricky42613) on 2025-04-25 (commit [`ea70638`](https://github.com/castorini/pyserini/commit/ea70638d56e4346ab8ae9ec205b1e278bcc5afe2))
+ Results reproduced by [@lzguan](https://github.com/lzguan) on 2025-05-02 (commit [`252ee06`](https://github.com/castorini/pyserini/commit/252ee0695c0a533153cd4e769380bbef0edaae7f))
+ Results reproduced by [@mindlesstruffle](https://github.com/mindlesstruffle) on 2025-07-15 (commit [`b5d4838`](https://github.com/castorini/pyserini/commit/b5d48381c171e0ac36cd0c2523fe77b7bfe45435))
+ Results reproduced by [@FarmersWrap](https://github.com/FarmersWrap) on 2025-11-02 (commit [`80395dc`](https://github.com/castorini/pyserini/commit/80395dc7b6e0d5c045f4dcf4ef8e61958ec636ca))
+ Results reproduced by [@minj22](https://github.com/minj22) on 2025-11-05 (commit [`0fc0b62`](https://github.com/castorini/pyserini/commit/0fc0b62246d863dedaa35d0dd4832276aa7fd08b))
+ Results reproduced by [@ipouyall](https://github.com/ipouyall) on 2025-11-05 (commit [`7e54c0e`](https://github.com/castorini/pyserini/commit/7e54c0e745b073b49fc169ccdda9875cdaa7af85))
+ Results reproduced by [@AdrianGri](https://github.com/adriangri) on 2025-11-12 (commit [`f4a8d0e`](https://github.com/castorini/pyserini/commit/f4a8d0ebfd233d703f1196ba3c679d92ceff51e6))
+ Results reproduced by [@Amirhosseinpoor](https://github.com/Amirhosseinpoor) on 2025-11-13 (commit [`f4a8d0e`](https://github.com/castorini/pyserini/commit/f4a8d0ebfd233d703f1196ba3c679d92ceff51e6))
+ Results reproduced by [@jianxyou](https://github.com/jianxyou) on 2025-11-19 (commit [`7fd6115`](https://github.com/castorini/pyserini/commit/7fd6115779a575729c55dc35bf6101f17e8a6597))
+ Results reproduced by [@xincanfeng](https://github.com/xincanfeng) on 2025-11-19 (commit [`7fd6115`](https://github.com/castorini/pyserini/commit/7fd6115779a575729c55dc35bf6101f17e8a6597))
+ Results reproduced by [@ball2004244](https://github.com/ball2004244) on 2025-11-23 (commit [`cadcbd9`](https://github.com/castorini/pyserini/commit/cadcbd9107633017f25fb72ec16ecb6ad2336bcf))
+ Results reproduced by [@RudraMantri123](https://github.com/RudraMantri123) on 2025-11-28 (commit [`566243c`](https://github.com/castorini/pyserini/commit/566243c80a2d4e3defac98d38c4d07a3b10341f9))
+ Results reproduced by [@Kushion32](https://github.com/Kushion32) on 2025-12-09 (commit [`301db78`](https://github.com/castorini/pyserini/commit/301db7838b13e229fdbe8027d972cefd2122dfdf))
+ Results reproduced by [@Hasebul21](https://github.com/Hasebul21) on 2025-12-10 (commit [`d26c2fd`](https://github.com/castorini/pyserini/commit/d26c2fd224439ca564fe9d2b9e2be580391f1275))
+ Results reproduced by [@MehdiJmlkh](https://github.com/MehdiJmlkh) on 2025-12-10 (commit [`d26c2fd`](https://github.com/castorini/pyserini/commit/d26c2fd224439ca564fe9d2b9e2be580391f1275))
+ Results reproduced by [@MuhammadAli13562](https://github.com/MuhammadAli13562) on 2025-12-18 (commit [`e4bf66e`](https://github.com/castorini/pyserini/commit/e4bf66e77eadcfff29637fd10b31fc4b236a9be7))
+ Results reproduced by [@Hossein-Molaeian](https://github.com/Hossein-Molaeian) on 2025-12-19 (commit [`fee9962`](https://github.com/castorini/pyserini/commit/fee9962f97ba4b2f362c0f4c84908f15f61424e6))
+ Results reproduced by [@anjanpa](https://github.com/anjanpa) on 2025-12-22 (commit [`d12db6a`](https://github.com/castorini/pyserini/commit/d12db6abed1cc9e7a20f8d5685d2e133005aa0a9))
+ Results reproduced by [@nli33](https://github.com/nli33) on 2025-12-26 (commit [`d12db6a`](https://github.com/castorini/pyserini/commit/d12db6abed1cc9e7a20f8d5685d2e133005aa0a9))
+ Results reproduced by [@VarnitOS](https://github.com/VarnitOS) on 2025-12-29 (commit [`4106eed`](https://github.com/castorini/pyserini/commit/4106eed08a62f9c2631a267eb4863649ee2b748e))
+ Results reproduced by [@zizimind](https://github.com/zizimind) on 2026-01-07 (commit [`74d7182`](https://github.com/castorini/pyserini/commit/74d7182004e4380e3cf0caf993375a25c1bcc5dc))
+ Results reproduced by [@izzat5233](https://github.com/izzat5233) on 2026-01-17 (commit [`4bfbb9e`](https://github.com/castorini/pyserini/commit/4bfbb9e144872b9223359ee6bac0bc595c0734d6))
+ Results reproduced by [@aaryanshroff](https://github.com/aaryanshroff) on 2026-01-27 (commit [`9e92b42`](https://github.com/castorini/pyserini/commit/9e92b4291fd30faad4b64bdd0ddba2d106694ed5))
+ Results reproduced by [@maherapp](https://github.com/maherapp) on 2026-02-01 (commit [`e9b559c`](https://github.com/castorini/pyserini/commit/e9b559c32c10893ae61c12a0c1e9ee2b264a2e41))
+ Results reproduced by [@Karrrthik](https://github.com/Karrrthik) on 2026-02-20 (commit [`2cecfb0`](https://github.com/castorini/pyserini/commit/2cecfb02eeb68cac2603cd2959ac3519bb4296cd))
+ Results reproduced by [@VCY019](https://github.com/VCY019) on 2026-03-02 (commit [`bcae91d`](https://github.com/castorini/pyserini/commit/bcae91d0e284e5650e99ce1125d98397503a295d))
+ Results reproduced by [@raghav-ai](https://github.com/raghav-ai) on 2026-03-03 (commit [`99e2810`](https://github.com/castorini/pyserini/commit/99e28100860ac226a9e04cb4d65090d2d101d894))
+ Results reproduced by [@justin13888](https://github.com/justin13888) on 2026-03-18 (commit [`76c95a4`](https://github.com/castorini/pyserini/commit/76c95a455c4750e373ed2a9feb2528ffe8e5d3ba))
+ Results reproduced by [@namatvir](https://github.com/namatvir) on 2026-03-21 (commit [`b3922b8`](https://github.com/castorini/pyserini/commit/b3922b83765e4d5ec2a7878450fcade1370a1999))
+ Results reproduced by [@egekaya1](https://github.com/egekaya1) on 2026-03-29 (commit [`59dfd0e`](https://github.com/castorini/pyserini/commit/59dfd0e363681691efad161fac8cc734c2ebebb8))
+ Results reproduced by [@ShanaxWorld](https://github.com/ShanaxWorld) on 2026-04-05 (commit [`eba5ad0`](https://github.com/castorini/pyserini/commit/eba5ad0c6417d8c1e51c870789dcfa968de31776))
+ Results reproduced by [@h79yan](https://github.com/h79yan) on 2026-04-12 (commit [`b973a40`](https://github.com/castorini/pyserini/commit/b973a40904cde63a23257b9342a6b786ea43d52e))
+ Results reproduced by [@kwamearhinPORTFL](https://github.com/kwamearhinPORTFL) on 2026-04-23 (commit [`a8d2625`](https://github.com/castorini/pyserini/commit/a8d26258d37894379fc8a8988e9f49050e990940))
+ Results reproduced by [@Zixi-Sam-Tang](https://github.com/Zixi-Sam-Tang) on 2026-04-23 (commit [`b823fb0`](https://github.com/castorini/pyserini/commit/b823fb0af8c48e5a5163949dd499271336fe8f63))
+ Results reproduced by [@alex-wang101](https://github.com/alex-wang101) on 2026-04-25 (commit [`e9cd125`](https://github.com/castorini/pyserini/commit/e9cd1250b2fafa2b806fdb1214c121b2c6e991a7))
+ Results reproduced by [@Seun-Ajayi](https://github.com/Seun-Ajayi) on 2026-04-26 (commit [`1f12c67`](https://github.com/castorini/pyserini/commit/1f12c6760c95f36f87757d3efa0e3a7a7f2d9fc8))
+ Results reproduced by [@TahseenSust](https://github.com/TahseenSust) on 2026-04-29 (commit [`c8e8273`](https://github.com/castorini/pyserini/commit/c8e82737077c0990a501927b688cd014b29b4fa7))
+ Results reproduced by [@mohamedshakir3](https://github.com/mohamedshakir3) on 2026-05-02 (commit [`7ed1f31`](https://github.com/castorini/pyserini/commit/7ed1f31e74db66e75c41f5f95b92f5ccfeaced31))
+ Results reproduced by [@tqmsh](https://github.com/tqmsh) on 2026-05-03 (commit [`6adee73`](https://github.com/castorini/pyserini/commit/6adee73cf36255056a1c46dc5ecdb4b29b9ce1c5))
+ Results reproduced by [@mazleon](https://github.com/mazleon) on 2026-05-03 (commit [`6adee73`](https://github.com/castorini/pyserini/commit/6adee73cf36255056a1c46dc5ecdb4b29b9ce1c5))
+ Results reproduced by [@blissuche90](https://github.com/blissuche90) on 2026-05-04 (commit [`7ed1f31`](https://github.com/castorini/pyserini/commit/7ed1f31e74db66e75c41f5f95b92f5ccfeaced31))
+ Results reproduced by [@nasazzam](https://github.com/nasazzam) on 2026-05-13 (commit [`f8c4bd6`](https://github.com/castorini/pyserini/commit/f8c4bd6b53dc5cd661ba1c1741a438ae9c593571))
+ Results reproduced by [@VanshJain4](https://github.com/VanshJain4) on 2026-05-14 (commit [`b0bf30c`](https://github.com/castorini/pyserini/commit/b0bf30c9352e3dece016499840ef635fff5e98f3))
+ Results reproduced by [@Adebara123](https://github.com/Adebara123) on 2026-05-15 (commit [`e5d3a4a`](https://github.com/castorini/pyserini/commit/e5d3a4ae89c1da8a2ada97293278cd1f7142ee58))
+ Results reproduced by [@Bashir486](https://github.com/Bashir486) on 2026-05-22 (commit [`21a411a`](https://github.com/castorini/pyserini/commit/21a411aa65b88b01ed415ee6469df7a871537b43))
+ Results reproduced by [@masud70](https://github.com/masud70) on 2026-05-23 (commit [`21a411a`](https://github.com/castorini/pyserini/commit/21a411aa65b88b01ed415ee6469df7a871537b43))
+ Results reproduced by [@ibot1](https://github.com/ibot1) on 2026-05-23 (commit [`21a411a`](https://github.com/castorini/pyserini/commit/21a411aa65b88b01ed415ee6469df7a871537b43))
+ Results reproduced by [@grf932](https://github.com/grf932) on 2026-05-30 (commit [`4536186`](https://github.com/castorini/pyserini/commit/45361866da443a8127bf964f2095703dfd7b19a6))
+ Results reproduced by [@amulyabenarji777](https://github.com/amulyabenarji777) on 2026-05-30 (commit [`4536186`](https://github.com/castorini/pyserini/commit/45361866da443a8127bf964f2095703dfd7b19a6))
+ Results reproduced by [@Hayanaanaa](https://github.com/Hayanaanaa) on 2026-06-01 (commit [`95e88d0`](https://github.com/castorini/pyserini/commit/95e88d0e09c07a1c30b5aedbca2fc1b7deb95fe0))
+ Results reproduced by [@Maroibo](https://github.com/Maroibo) on 2026-06-02 (commit [`95e88d0`](https://github.com/castorini/pyserini/commit/95e88d0e09c07a1c30b5aedbca2fc1b7deb95fe0))
+ Results reproduced by [@rhea2801](https://github.com/rhea2801) on 2026-06-06 (commit [`0238dc5`](https://github.com/castorini/pyserini/commit/0238dc5e9a845625686b9ff89435dc607eed5f59))
+ Results reproduced by [@zxTomw](https://github.com/zxTomw) on 2026-06-11 (commit [`ab2d0bf`](https://github.com/castorini/pyserini/commit/ab2d0bf571d975c14f9d2b68a9058adebdf8894c))
+ Results reproduced by [@kenoi1](https://github.com/kenoi1) on 2026-06-12 (commit [`acf1698`](https://github.com/castorini/pyserini/commit/acf1698ea4cef1e76a8a2545b2b490fefa08ffef))
+ Results reproduced by [@nayanananto](https://github.com/nayanananto) on 2026-06-14 (commit [`30a1bba`](https://github.com/castorini/pyserini/commit/30a1bba1b409662787404208a0f8d5268a1b31b2))
+ Results reproduced by [@farhadmoradi66](https://github.com/farhadmoradi66) on 2026-06-19 (commit [`08fd23b`](https://github.com/castorini/pyserini/commit/08fd23b1262213c63661948f7b084fb3eb23ac2a))
+ Results reproduced by [@MasrurAjhor](https://github.com/MasrurAjhor) on 2026-06-21 (commit [`42ff49c`](https://github.com/castorini/pyserini/commit/42ff49c1393de811f46674188411a6970e0c85c6))
+ Results reproduced by [@Quaden2307](https://github.com/Quaden2307) on 2026-06-21 (commit [`42ff49c`](https://github.com/castorini/pyserini/commit/42ff49c1393de811f46674188411a6970e0c85c6))
+ Results reproduced by [@k22mitta](https://github.com/k22mitta) on 2026-06-28 (commit [`6d03d1e`](https://github.com/castorini/pyserini/commit/6d03d1e43e5d6bc424f4bd46ac978891661fcb55))
+ Results reproduced by [@sparshshah19](https://github.com/sparshshah19) on 2026-06-29 (commit [`6f48030`](https://github.com/castorini/pyserini/commit/6f48030cf786280625bc3ed6d2743374bd099e57))
+ Results reproduced by [@JonHolman](https://github.com/JonHolman) on 2026-06-29 (commit [`6d03d1e`](https://github.com/castorini/pyserini/commit/6d03d1e43e5d6bc424f4bd46ac978891661fcb55))
+ Results reproduced by [@Fustigate8933](https://github.com/Fustigate8933) on 2026-07-01 (commit [`ef7398b`](https://github.com/castorini/pyserini/commit/ef7398baec47c18a90757ce6d1cc815682432e1a))
+ Results reproduced by [@yashs33244](https://github.com/yashs33244) on 2026-07-05 (commit [`ef7398b`](https://github.com/castorini/pyserini/commit/ef7398baec47c18a90757ce6d1cc815682432e1a))
+ Results reproduced by [@muhammad-ali-arshad](https://github.com/muhammad-ali-arshad) on 2026-07-05 (commit [`ef7398b`](https://github.com/castorini/pyserini/commit/ef7398baec47c18a90757ce6d1cc815682432e1a))
+ Results reproduced by [@sepidfs](https://github.com/sepidfs) on 2026-07-09 (commit [`ef7398b`](https://github.com/castorini/pyserini/commit/ef7398baec47c18a90757ce6d1cc815682432e1a))
+ Results reproduced by [@NMA19](https://github.com/NMA19) on 2026-07-12 (commit [`e81bbf2`](https://github.com/castorini/pyserini/commit/e81bbf2cc89c83b327ad11bf460e8a9692b2bb83))
+ Results reproduced by [@abduldattijo](https://github.com/abduldattijo) on 2026-07-12 (commit [`e81bbf2`](https://github.com/castorini/pyserini/commit/e81bbf2cc89c83b327ad11bf460e8a9692b2bb83))
+ Results reproduced by [@abubinfahd](https://github.com/abubinfahd) on 2026-07-13 (commit [`e81bbf2`](https://github.com/castorini/pyserini/commit/e81bbf2cc89c83b327ad11bf460e8a9692b2bb83))
+ Results reproduced by [@sadia213](https://github.com/sadia213) on 2026-07-13 (commit [`e81bbf2`](https://github.com/castorini/pyserini/commit/e81bbf2cc89c83b327ad11bf460e8a9692b2bb83))
+ Results reproduced by [@mfrashidi](https://github.com/mfrashidi) on 2026-07-15 (commit [`a5a5b33`](https://github.com/castorini/pyserini/commit/a5a5b33d7b648cba2597230deefed73ed85f7eff))
+ Results reproduced by [@Leonoaix](https://github.com/Leonoaix) on 2026-07-16 (commit [`50e5dc8`](https://github.com/castorini/pyserini/commit/50e5dc8737538eb82dbe3592e53f736e175daac7))
+ Results reproduced by [@ayesha12321](https://github.com/ayesha12321) on 2026-07-25 (commit [`8f6964c`](https://github.com/castorini/pyserini/commit/8f6964c95d01980b1700381998c2448d9e6232de))
+ Results reproduced by [@carlosp2001](https://github.com/carlosp2001) on 2026-07-26 (commit [`282c69d`](https://github.com/castorini/pyserini/commit/282c69d77b230e52eba5cff681bc80af51492bbc))
+ Results reproduced by [@mihiit](https://github.com/mihiit) on 2026-07-27 (commit [`39d1383`](https://github.com/castorini/pyserini/commit/39d1383c0ab350dee2ea65994c298a440ae3236e))
+ Results reproduced by [@BakaryGibba](https://github.com/BakaryGibba) on 2026-07-27 (commit [`8f6964c`](https://github.com/castorini/pyserini/commit/8f6964c95d01980b1700381998c2448d9e6232de))
+ Results reproduced by [@niloy-biswas](https://github.com/niloy-biswas) on 2026-07-30 (commit [`8f6964c`](https://github.com/castorini/pyserini/commit/8f6964c95d01980b1700381998c2448d9e6232de))
+ Results reproduced by [@dawoodkhandev](https://github.com/dawoodkhandev) on 2026-08-03 (commit [`9dcc206`](https://github.com/castorini/pyserini/commit/9dcc2063187b0d9770af2580a964091f1a08252b))
+ Results reproduced by [@Hamza-Nadif](https://github.com/Hamza-Nadif) on 2026-08-04 (commit [`7b13d9b`](https://github.com/castorini/pyserini/commit/7b13d9ba2dbb07bd6ceee269564f972a394f26ac))
+ Results reproduced by [@nomsou](https://github.com/nomsou) on 2026-08-07 (commit [`b81d99c`](https://github.com/castorini/pyserini/commit/b81d99c868e39cdbc9e420425e9b123dfa55bb95))
+ Results reproduced by [@Navid-Ebadi-2003](https://github.com/Navid-Ebadi-2003) on 2026-08-09 (commit [`583bbda`](https://github.com/castorini/pyserini/commit/583bbda9413bf81a57f043c7a2c9b3009dfc34ec))
+ Results reproduced by [@mehra-es](https://github.com/mehra-es) on 2026-08-11 (commit [`7f46990`](https://github.com/castorini/pyserini/commit/7f46990ecf3e3c7419de0ffb91fc8bfef4eaabcf))
+ Results reproduced by [@akshaldhal](https://github.com/akshaldhal) on 2026-08-12 (commit [`c16016f`](https://github.com/castorini/pyserini/commit/c16016f315feb83b0c4279cc69c8586dab33f424))
+ Results reproduced by [@Rex-fortune](https://github.com/Rex-fortune) on 2026-08-12 (commit [`583bbda`](https://github.com/castorini/pyserini/commit/583bbda9413bf81a57f043c7a2c9b3009dfc34ec))
+ Results reproduced by [@AhmadT198](https://github.com/AhmadT198) on 2026-08-16 (commit [`f8af512`](https://github.com/castorini/pyserini/commit/f8af512b484848924d462a67dd0d1cdcd419eb64))
+ Results reproduced by [@Evan-Lowry](https://github.com/Evan-Lowry) on 2026-08-17 (commit [`c16016f`](https://github.com/castorini/pyserini/commit/c16016f315feb83b0c4279cc69c8586dab33f424))
+ Results reproduced by [@sattipraveena3-sudo](https://github.com/sattipraveena3-sudo) on 2026-08-21 (commit [`e863f8e`](https://github.com/castorini/pyserini/commit/e863f8e301990cab979f327f5b292ddfcc94a1f7))
+ Results reproduced by [@agnesoyedokun](https://github.com/agnesoyedokun) on 2026-08-22 (commit [`9a5330a`](https://github.com/castorini/pyserini/commit/9a5330a2dcbabda99ccf70c6237a7caa92d5cef4))
+ Results reproduced by [@Ali-Sherazii](https://github.com/Ali-Sherazii) on 2026-08-25 (commit [`71072b4`](https://github.com/castorini/pyserini/commit/71072b4c94a1a6ba3d627f8b602b28fa2d9b9400))
+ Results reproduced by [@seangebob](https://github.com/seangebob) on 2026-08-26 (commit [`d476ebc`](https://github.com/castorini/pyserini/commit/d476ebc4fe1af2f3dee149bc2caec700a69e811f))
+ Results reproduced by [@nointro3493](https://github.com/nointro3493) on 2026-08-29 (commit [`9a5330a`](https://github.com/castorini/pyserini/commit/9a5330a2dcbabda99ccf70c6237a7caa92d5cef4))
+ Results reproduced by [@taherb22](https://github.com/taherb22) on 2026-08-30 (commit [`45b6ca2`](https://github.com/castorini/pyserini/commit/45b6ca2cbf14f61a38b6391b641e232fecba15a3))
+ Results reproduced by [@iwis19](https://github.com/iwis19) on 2026-08-30 (commit [`45b6ca2`](https://github.com/castorini/pyserini/commit/45b6ca2cbf14f61a38b6391b641e232fecba15a3))
+ Results reproduced by [@jnx01](https://github.com/jnx01) on 2026-08-31 (commit [`3664a5d`](https://github.com/castorini/pyserini/commit/3664a5dc840696471cd94ae5e3a51d4635c77edc))
+ Results reproduced by [@sliverdancer](https://github.com/sliverdancer) on 2026-09-01 (commit [`9a5330a`](https://github.com/castorini/pyserini/commit/9a5330a2dcbabda99ccf70c6237a7caa92d5cef4))
+ Results reproduced by [@ParsaA2006](https://github.com/ParsaA2006) on 2026-09-04 (commit [`b791648`](https://github.com/castorini/pyserini/commit/b791648ea88f301cc48d1e53943cae441ba068d8))
+ Results reproduced by [@Ben-geo](https://github.com/Ben-geo) on 2026-09-05 (commit [`b791648`](https://github.com/castorini/pyserini/commit/b791648ea88f301cc48d1e53943cae441ba068d8))
+ Results reproduced by [@mentaltraffic](https://github.com/mentaltraffic) on 2026-09-05 (commit [`b791648`](https://github.com/castorini/pyserini/commit/b791648ea88f301cc48d1e53943cae441ba068d8))
+ Results reproduced by [@datascientist970](https://github.com/datascientist970) on 2026-09-05 (commit [`7f46990`](https://github.com/castorini/pyserini/commit/7f46990ecf3e3c7419de0ffb91fc8bfef4eaabcf))
+ Results reproduced by [@kamrankhoxa](https://github.com/kamrankhoxa) on 2026-09-07 (commit [`139adc8`](https://github.com/castorini/pyserini/commit/139adc808413158c09510a7341cd6dcd3f122acc))
+ Results reproduced by [@zhouwinston1](https://github.com/zhouwinston1) on 2026-09-08 (commit [`a573331`](https://github.com/castorini/pyserini/commit/a573331fa442d7e0e78a3075f86daab99dad9af4))
+ Results reproduced by [@tanvirsarao](https://github.com/tanvirsarao) on 2026-09-09 (commit [`b0ad282`](https://github.com/castorini/pyserini/commit/b0ad28270848f9b34ca822827bf5f71717255e84))
+ Results reproduced by [@ahmadsiddiqui25](https://github.com/ahmadsiddiqui25) on 2026-09-13 (commit [`1cfdc41`](https://github.com/castorini/pyserini/commit/1cfdc418e5f61c5164914c0844ab6f6a9550683e))
+ Results reproduced by [@Pasindu-Madhuwantha](https://github.com/Pasindu-Madhuwantha) on 2026-09-13 (commit [`1cfdc41`](https://github.com/castorini/pyserini/commit/1cfdc418e5f61c5164914c0844ab6f6a9550683e))
+ Results reproduced by [@Kiarash-Ghaderi](https://github.com/Kiarash-Ghaderi) on 2026-09-13 (commit [`1cfdc41`](https://github.com/castorini/pyserini/commit/1cfdc418e5f61c5164914c0844ab6f6a9550683e))
+ Results reproduced by [@ivan2001kkk](https://github.com/ivan2001kkk) on 2026-09-13 (commit [`e1987ac`](https://github.com/castorini/pyserini/commit/e1987ac04443fa7b96a2e19c3d5062d3c734fa31))
+ Results reproduced by [@Ajay9450](https://github.com/Ajay9450) on 2026-09-15 (commit [`8cd04a8`](https://github.com/castorini/pyserini/commit/8cd04a8cc6f561f2c1d8dc89eaf4fbe83e9bad43))
+ Results reproduced by [@nimra-maqbool](https://github.com/nimra-maqbool) on 2026-09-15 (commit [`9ce69a0`](https://github.com/castorini/pyserini/commit/9ce69a00af048cc45c794989fd03ac2e1304924f))
+ Results reproduced by [@zahid111777](https://github.com/zahid111777) on 2026-09-16 (commit [`48cf385`](https://github.com/castorini/pyserini/commit/48cf385d927c33a4521876b253fe35cec65fb086))
+ Results reproduced by [@Daveed-shee](https://github.com/Daveed-shee) on 2026-09-19 (commit [`c6a9c9f`](https://github.com/castorini/pyserini/commit/c6a9c9f5ca5bed4af922a0e1f0bd2f9b9cb32577))
+ Results reproduced by [@Ehren-Chuah](https://github.com/Ehren-Chuah) on 2026-09-20 (commit [`c6a9c9f`](https://github.com/castorini/pyserini/commit/c6a9c9f5ca5bed4af922a0e1f0bd2f9b9cb32577))
+ Results reproduced by [@Firdovsirz](https://github.com/Firdovsirz) on 2026-09-21 (commit [`1227305`](https://github.com/castorini/pyserini/commit/1227305c19ddead8031e2532d55b12a1cfb2bd46))
+ Results reproduced by [@WahajAli14](https://github.com/WahajAli14) on 2026-09-21 (commit [`6591a33`](https://github.com/castorini/pyserini/commit/6591a3320737d31c652311743dae760438af0758))
+ Results reproduced by [@bmqube](https://github.com/bmqube) on 2026-09-23 (commit [`bd361f2`](https://github.com/castorini/pyserini/commit/bd361f26a0d6bbf66469a2c025cb0a12cba9a2df))
+ Results reproduced by [@mankydanky](https://github.com/mankydanky) on 2026-09-25 (commit [`bd361f2`](https://github.com/castorini/pyserini/commit/bd361f26a0d6bbf66469a2c025cb0a12cba9a2df))
+ Results reproduced by [@nabirarashid](https://github.com/nabirarashid) on 2026-09-26 (commit [`527c917`](https://github.com/castorini/pyserini/commit/527c917120ff154f84b09ff2b69dc8946085aae4))
+ Results reproduced by [@UmmayMaimonaChaman](https://github.com/UmmayMaimonaChaman) on 2026-09-28 (commit [`d3e2f33`](https://github.com/castorini/pyserini/commit/d3e2f337696c8a78b0c2fbc8f17b651a115eb653))
+ Results reproduced by [@GavinYou4](https://github.com/GavinYou4) on 2026-09-28 (commit [`cbee418`](https://github.com/castorini/pyserini/commit/cbee418be2df7ccecc2fe1344585523ee8f4429c))
+ Results reproduced by [@HasanMahmudShanto](https://github.com/HasanMahmudShanto) on 2026-10-03 (commit [`2aa191a`](https://github.com/castorini/pyserini/commit/2aa191adb329ae33002a27653e8ad53fab01f6ba))
+ Results reproduced by [@ifeanyidike](https://github.com/ifeanyidike) on 2026-10-03 (commit [`2aa191a`](https://github.com/castorini/pyserini/commit/2aa191adb329ae33002a27653e8ad53fab01f6ba))
+ Results reproduced by [@AmirhosseinGhobakhloo](https://github.com/AmirhosseinGhobakhloo) on 2026-10-04 (commit [`cbee418`](https://github.com/castorini/pyserini/commit/cbee418be2df7ccecc2fe1344585523ee8f4429c))
+ Results reproduced by [@rs105](https://github.com/rs105) on 2026-10-04 (commit [`2aa191a`](https://github.com/castorini/pyserini/commit/2aa191adb329ae33002a27653e8ad53fab01f6ba))
+ Results reproduced by [@gauraang01](https://github.com/gauraang01) on 2026-10-05 (commit [`2aa191a`](https://github.com/castorini/pyserini/commit/2aa191adb329ae33002a27653e8ad53fab01f6ba))
+ Results reproduced by [@aidanyee17](https://github.com/aidanyee17) on 2026-10-06 (commit [`2aa191a`](https://github.com/castorini/pyserini/commit/2aa191adb329ae33002a27653e8ad53fab01f6ba))
+ Results reproduced by [@htanugarapur](https://github.com/htanugarapur) on 2026-10-07 (commit [`2aa191a`](https://github.com/castorini/pyserini/commit/2aa191adb329ae33002a27653e8ad53fab01f6ba))
+ Results reproduced by [@utkarshg20](https://github.com/utkarshg20) on 2026-10-07 (commit [`b875d19`](https://github.com/castorini/pyserini/commit/b875d19a6ba5bd5d228e269a5f9ece3934c79360))
+ Results reproduced by [@Chen1919](https://github.com/Chen1919) on 2026-10-07 (commit [`55c7216`](https://github.com/castorini/pyserini/commit/55c72164406ca8ec59cbf4c1f17f3f430d072d53))
+ Results reproduced by [@cryptic0053](https://github.com/cryptic0053) on 2026-10-09 (commit [`b875d19`](https://github.com/castorini/pyserini/commit/b875d19a6ba5bd5d228e269a5f9ece3934c79360))
+ Results reproduced by [@Fuad-Rafi](https://github.com/Fuad-Rafi) on 2026-10-09 (commit [`fbfe965`](https://github.com/castorini/pyserini/commit/fbfe965fce10960029c7c616165c657704b63050))
+ Results reproduced by [@james-yu2005](https://github.com/james-yu2005) on 2026-10-10 (commit [`3ab268d`](https://github.com/castorini/pyserini/commit/3ab268d22bdfce34520fdc37ec9a77327b4cc9d6))
+ Results reproduced by [@anabansal](https://github.com/anabansal) on 2026-10-11 (commit [`3ab268d`](https://github.com/castorini/pyserini/commit/3ab268d22bdfce34520fdc37ec9a77327b4cc9d6))
+ Results reproduced by [@nathyBekele](https://github.com/nathyBekele) on 2026-10-11 (commit [`3ab268d`](https://github.com/castorini/pyserini/commit/3ab268d22bdfce34520fdc37ec9a77327b4cc9d6))
+ Results reproduced by [@rasyosef](https://github.com/rasyosef) on 2026-10-12 (commit [`c42e4ff`](https://github.com/castorini/pyserini/commit/c42e4ff8da1e69254ccbb40c23685997598f712a))
+ Results reproduced by [@capemox](https://github.com/capemox) on 2026-10-13 (commit [`c42e4ff`](https://github.com/castorini/pyserini/commit/c42e4ff8da1e69254ccbb40c23685997598f712a))
+ Results reproduced by [@GuranshSinghKohli](https://github.com/GuranshSinghKohli) on 2026-10-16 (commit [`4c51783`](https://github.com/castorini/pyserini/commit/4c51783a0a686c6097b5cb9bb981e35e880123a6))
+ Results reproduced by [@Ninjacat10](https://github.com/Ninjacat10) on 2026-10-16 (commit [`2187cda`](https://github.com/castorini/pyserini/commit/2187cda8b8a9f91dd009f251f5af6c6992471f0f))
+ Results reproduced by [@somanshudev](https://github.com/somanshudev) on 2026-10-17 (commit [`4c51783`](https://github.com/castorini/pyserini/commit/4c51783a0a686c6097b5cb9bb981e35e880123a6))
+ Results reproduced by [@isogand](https://github.com/isogand) on 2026-10-17 (commit [`2b81573`](https://github.com/castorini/pyserini/commit/2b815732976f8d7841a22dac632760ef0e7d7498))
+ Results reproduced by [@Kannav02](https://github.com/Kannav02) on 2026-10-17 (commit [`d507fc6`](https://github.com/castorini/pyserini/commit/d507fc64a8757938e36de6e31ab03203b8fcd4c6))
+ Results reproduced by [@natty6418](https://github.com/natty6418) on 2026-10-17 (commit [`d507fc6`](https://github.com/castorini/pyserini/commit/d507fc64a8757938e36de6e31ab03203b8fcd4c6))
+ Results reproduced by [@mahmoudfarhat13](https://github.com/mahmoudfarhat13) on 2026-10-19 (commit [`0042ad3`](https://github.com/castorini/pyserini/commit/0042ad3118817858e525dd9cc2e786d9cc3f2810))
+ Results reproduced by [@msghik](https://github.com/msghik) on 2026-10-19 (commit [`e73f360`](https://github.com/castorini/pyserini/commit/e73f360ca37c24b20e5b6dce42a81c837d88b100))
+ Results reproduced by [@garvitkaushik-123](https://github.com/garvitkaushik-123) on 2026-10-20 (commit [`71ab9d7`](https://github.com/castorini/pyserini/commit/71ab9d77191c3ea930592edca4caa8e35068aa91))
+ Results reproduced by [@saadbinather](https://github.com/saadbinather) on 2026-10-20 (commit [`ef7c2ed`](https://github.com/castorini/pyserini/commit/ef7c2edf71e0402bca8d8826d3c7b55d42d6fabb))
+ Results reproduced by [@BingjieQian-cs](https://github.com/BingjieQian-cs) on 2026-10-21 (commit [`71ab9d7`](https://github.com/castorini/pyserini/commit/71ab9d77191c3ea930592edca4caa8e35068aa91))
+ Results reproduced by [@Jaasia25](https://github.com/Jaasia25) on 2026-10-22 (commit [`803cced`](https://github.com/castorini/pyserini/commit/803cced6c5e1fdfe4a35411591fffccafa36b022))
+ Results reproduced by [@moghazym](https://github.com/moghazym) on 2026-10-24 (commit [`03faa9a`](https://github.com/castorini/pyserini/commit/03faa9ac1709dcc142bd7d1b489df982e9313d84))
+ Results reproduced by [@AliMohammadiiii](https://github.com/AliMohammadiiii) on 2026-10-24 (commit [`03faa9a`](https://github.com/castorini/pyserini/commit/03faa9ac1709dcc142bd7d1b489df982e9313d84))
+ Results reproduced by [@mobinano](https://github.com/mobinano) on 2026-10-24 (commit [`59cd35f`](https://github.com/castorini/pyserini/commit/59cd35fb85f46ab517a68db7ac9b180f6dfd6dbb))
+ Results reproduced by [@Dristy03](https://github.com/Dristy03) on 2026-10-24 (commit [`bc2a172`](https://github.com/castorini/pyserini/commit/bc2a172c1143a3233cc320c12068a312a4151958))
+ Results reproduced by [@paudelanil](https://github.com/paudelanil) on 2026-10-26 (commit [`9a89de0`](https://github.com/castorini/pyserini/commit/9a89de0348e03f722d1cb6d67f5cdc68e7609712))
+ Results reproduced by [@StephenRebel](https://github.com/StephenRebel) on 2026-10-27 (commit [`bc2a172`](https://github.com/castorini/pyserini/commit/bc2a172c1143a3233cc320c12068a312a4151958))
+ Results reproduced by [@orangepineapple](https://github.com/orangepineapple) on 2026-10-28 (commit [`bc2a172`](https://github.com/castorini/pyserini/commit/bc2a172c1143a3233cc320c12068a312a4151958))
+ Results reproduced by [@Jamal-Ahmed-Khan](https://github.com/Jamal-Ahmed-Khan) on 2026-10-28 (commit [`52ace58`](https://github.com/castorini/pyserini/commit/52ace582dd46ae444f16e91cef4702d46d5a719c))
+ Results reproduced by [@AwwalMudashir](https://github.com/AwwalMudashir) on 2026-10-30 (commit [`bc2a172`](https://github.com/castorini/pyserini/commit/bc2a172c1143a3233cc320c12068a312a4151958))
+ Results reproduced by [@bardia1122](https://github.com/bardia1122) on 2026-10-31 (commit [`6602a8e`](https://github.com/castorini/pyserini/commit/6602a8e2b447365f1bdbcb4a333dc752c2a9694a))
+ Results reproduced by [@pawansapkota100](https://github.com/pawansapkota100) on 2026-10-31 (commit [`3c1b8b8`](https://github.com/castorini/pyserini/commit/3c1b8b8f6c3f60a756398d73c42817e58a67869d))
+ Results reproduced by [@junieberry](https://github.com/junieberry) on 2026-10-31 (commit [`6602a8e`](https://github.com/castorini/pyserini/commit/6602a8e2b447365f1bdbcb4a333dc752c2a9694a))
+ Results reproduced by [@oma452](https://github.com/oma452) on 2026-11-02 (commit [`30895d0`](https://github.com/castorini/pyserini/commit/30895d0a85ee5c4014736db1106a70320403a4ab))
+ Results reproduced by [@nothingdev32](https://github.com/nothingdev32) on 2026-11-03 (commit [`4d8170f`](https://github.com/castorini/pyserini/commit/4d8170fbecce5e6d1077109124f5d0bfe6c9d1df))
+ Results reproduced by [@fakhirhassan](https://github.com/fakhirhassan) on 2026-11-05 (commit [`6602a8e`](https://github.com/castorini/pyserini/commit/6602a8e2b447365f1bdbcb4a333dc752c2a9694a))
+ Results reproduced by [@marwa-kiani17](https://github.com/marwa-kiani17) on 2026-11-05 (commit [`8b4d2b8`](https://github.com/castorini/pyserini/commit/8b4d2b8e1bb7653bd492f896c87d33649223cc47))
+ Results reproduced by [@karanverma](https://github.com/karanverma) on 2026-11-05 (commit [`1948695`](https://github.com/castorini/pyserini/commit/19486954995f4517c670881145caf2f284f3be22))
+ Results reproduced by [@vardah-ch](https://github.com/vardah-ch) on 2026-11-08 (commit [`c846a61`](https://github.com/castorini/pyserini/commit/c846a610e224ff12155519be214bc12a5a794e24))
+ Results reproduced by [@rabiyasalehjee](https://github.com/rabiyasalehjee) on 2026-11-08 (commit [`c850268`](https://github.com/castorini/pyserini/commit/c850268135cba753c5d4aa16151eaf9399bc019f))
+ Results reproduced by [@Md7tz](https://github.com/Md7tz) on 2026-11-08 (commit [`98d326c`](https://github.com/castorini/pyserini/commit/98d326cd38bdab8a0f7e83d2dc6e0532e3638ec4))
+ Results reproduced by [@ghaus-malik](https://github.com/ghaus-malik) on 2026-11-09 (commit [`c76fe2f`](https://github.com/castorini/pyserini/commit/c76fe2fecda9ed79befae3c74a28ae6a4dbb3014))
+ Results reproduced by [@mrnabdulai](https://github.com/mrnabdulai) on 2026-11-09 (commit [`78d3d18`](https://github.com/castorini/pyserini/commit/78d3d180b10aaa2c722a0c08d5b43db1edf1a6e8))
+ Results reproduced by [@afroza-akter-cuet](https://github.com/afroza-akter-cuet) on 2026-11-10 (commit [`ce6c7b2`](https://github.com/castorini/pyserini/commit/ce6c7b2c6b747b93ffa7f07681ff063d86d9fd2f))
+ Results reproduced by [@MohammadAmanlou](https://github.com/MohammadAmanlou) on 2026-11-10 (commit [`2aa191a`](https://github.com/castorini/pyserini/commit/2aa191adb329ae33002a27653e8ad53fab01f6ba))
+ Results reproduced by [@MuhammadBilalKhan267](https://github.com/MuhammadBilalKhan267) on 2026-11-12 (commit [`70cf95d`](https://github.com/castorini/pyserini/commit/70cf95da2defae71a2cab39136ed77091f781a9b))
+ Results reproduced by [@stallionn](https://github.com/stallionn) on 2026-11-13 (commit [`70cf95d`](https://github.com/castorini/pyserini/commit/70cf95da2defae71a2cab39136ed77091f781a9b))
+ Results reproduced by [@nahid2003131](https://github.com/nahid2003131) on 2026-11-13 (commit [`70cf95d`](https://github.com/castorini/pyserini/commit/70cf95da2defae71a2cab39136ed77091f781a9b))
+ Results reproduced by [@musaarfah](https://github.com/musaarfah) on 2026-11-15 (commit [`ce6c7b2`](https://github.com/castorini/pyserini/commit/ce6c7b2c6b747b93ffa7f07681ff063d86d9fd2f))
+ Results reproduced by [@s4natk](https://github.com/s4natk) on 2026-11-17 (commit [`fe5ba10`](https://github.com/castorini/pyserini/commit/fe5ba101c37199038a08ac478e72fe566fbbb04b))
+ Results reproduced by [@UsmanGhias](https://github.com/UsmanGhias) on 2026-11-18 (commit [`88df101`](https://github.com/castorini/pyserini/commit/88df1014ad87dca35420368898d0b4a868dd14ef))
+ Results reproduced by [@capnmav77](https://github.com/capnmav77) on 2026-11-18 (commit [`dcddc58`](https://github.com/castorini/pyserini/commit/dcddc589f7987ec0c65d587c33b17eca75445011))
+ Results reproduced by [@sayyedwajih](https://github.com/sayyedwajih) on 2026-11-18 (commit [`3371237`](https://github.com/castorini/pyserini/commit/33712371e8964c42fe83faaac4b8f36ebb077839))
+ Results reproduced by [@AmirAshkanChavoshi](https://github.com/AmirAshkanChavoshi) on 2026-11-18 (commit [`3371237`](https://github.com/castorini/pyserini/commit/33712371e8964c42fe83faaac4b8f36ebb077839))
+ Results reproduced by [@MasihMoafi](https://github.com/MasihMoafi) on 2026-11-18 (commit [`3371237`](https://github.com/castorini/pyserini/commit/33712371e8964c42fe83faaac4b8f36ebb077839))
+ Results reproduced by [@pa06lak](https://github.com/pa06lak) on 2026-11-18 (commit [`3371237`](https://github.com/castorini/pyserini/commit/33712371e8964c42fe83faaac4b8f36ebb077839))
+ Results reproduced by [@sjyoo88](https://github.com/sjyoo88) on 2026-11-19 (commit [`88df101`](https://github.com/castorini/pyserini/commit/88df1014ad87dca35420368898d0b4a868dd14ef))
+ Results reproduced by [@dlim2011](https://github.com/dlim2011) on 2026-11-22 (commit [`fe5ba10`](https://github.com/castorini/pyserini/commit/fe5ba101c37199038a08ac478e72fe566fbbb04b))
+ Results reproduced by [@Harsh23Kashyap](https://github.com/Harsh23Kashyap) on 2026-11-23 (commit [`1371f15`](https://github.com/castorini/pyserini/commit/1371f150cbecb80287549844e83cad7c87130988))
+ Results reproduced by [@AASani29](https://github.com/AASani29) on 2026-11-24 (commit [`1371f15`](https://github.com/castorini/pyserini/commit/1371f150cbecb80287549844e83cad7c87130988))
+ Results reproduced by [@jainary4](https://github.com/jainary4) on 2026-11-26 (commit [`2308810`](https://github.com/castorini/pyserini/commit/2308810672463548bcdb0d5964fdf4efe558446c))
+ Results reproduced by [@prayaagm](https://github.com/prayaagm) on 2026-11-28 (commit [`c846a61`](https://github.com/castorini/pyserini/commit/c846a610e224ff12155519be214bc12a5a794e24))
+ Results reproduced by [@Ashish200528](https://github.com/Ashish200528) on 2026-11-29 (commit [`4eaceb2`](https://github.com/castorini/pyserini/commit/4eaceb247e4f8545387efe7b2d2efeb49def87a5))
+ Results reproduced by [@EithanY-Coder](https://github.com/EithanY-Coder) on 2026-11-29 (commit [`cd3d305`](https://github.com/castorini/pyserini/commit/cd3d3051023be79c62678aab8e595942c47621ae))
+ Results reproduced by [@kmalawany](https://github.com/kmalawany) on 2026-11-30 (commit [`23f5773`](https://github.com/castorini/pyserini/commit/23f57735b5418343b15a7009e3f6608e9e84719f))
+ Results reproduced by [@Anushagarg25](https://github.com/Anushagarg25) on 2026-12-01 (commit [`4eaceb2`](https://github.com/castorini/pyserini/commit/4eaceb247e4f8545387efe7b2d2efeb49def87a5))
+ Results reproduced by [@haaaarsh4](https://github.com/haaaarsh4) on 2026-12-06 (commit [`b38c650`](https://github.com/castorini/pyserini/commit/b38c650765f2e5372141b4656adc49c35a879c20))
+ Results reproduced by [@allannyang](https://github.com/allannyang) on 2026-12-06 (commit [`3fbf2d8`](https://github.com/castorini/pyserini/commit/3fbf2d828af8d5d7c5165658529e3071e404d278))
+ Results reproduced by [@evil-des](https://github.com/evil-des) on 2026-12-06 (commit [`fbfe965`](https://github.com/castorini/pyserini/commit/fbfe965fce10960029c7c616165c657704b63050))
+ Results reproduced by [@prabhgunbhatia](https://github.com/prabhgunbhatia) on 2026-12-07 (commit [`0d4039a`](https://github.com/castorini/pyserini/commit/0d4039ada65e5f7377eda324331c2a136964bfa1))
+ Results reproduced by [@ErfanMohammdpour](https://github.com/ErfanMohammdpour) on 2026-12-08 (commit [`2cb8d7a`](https://github.com/castorini/pyserini/commit/2cb8d7a7b3f26d978355c24faf6ed6bdffcbaa59))
+ Results reproduced by [@Aviciiiiii](https://github.com/Aviciiiiii) on 2026-12-08 (commit [`a1cbbd4`](https://github.com/castorini/pyserini/commit/a1cbbd41121e900582819b14a777885e5c401625))
+ Results reproduced by [@phl-blu](https://github.com/phl-blu) on 2026-12-10 (commit [`f180cb3`](https://github.com/castorini/pyserini/commit/f180cb3050c47138ff79e0518f30e5b0f35a2292))
+ Results reproduced by [@Juliahoyyy](https://github.com/Juliahoyyy) on 2026-12-11 (commit [`c8dd118`](https://github.com/castorini/pyserini/commit/c8dd11886772f681c35c5b22a04a4e094178702b))
+ Results reproduced by [@Dgupta3321](https://github.com/Dgupta3321) on 2026-12-12 (commit [`319c3fd`](https://github.com/castorini/pyserini/commit/319c3fd15d6916c0c313dbbbe404367f4584abdc))
+ Results reproduced by [@parsa-ghofrani](https://github.com/parsa-ghofrani) on 2026-12-14 (commit [`319c3fd`](https://github.com/castorini/pyserini/commit/319c3fd15d6916c0c313dbbbe404367f4584abdc))
+ Results reproduced by [@anirudhlakhotia](https://github.com/anirudhlakhotia) on 2026-12-16 (commit [`8da20b6`](https://github.com/castorini/pyserini/commit/8da20b6b51471048d72af19202634980e04bf48a))
+ Results reproduced by [@pooriyasafaei](https://github.com/pooriyasafaei) on 2026-12-18 (commit [`3e71c1d`](https://github.com/castorini/pyserini/commit/3e71c1dbfd3f85238508d01ffd340c4586600def))
+ Results reproduced by [@samkaypro](https://github.com/samkaypro) on 2026-12-19 (commit [`3e71c1d`](https://github.com/castorini/pyserini/commit/3e71c1dbfd3f85238508d01ffd340c4586600def))
+ Results reproduced by [@RxWhizz](https://github.com/RxWhizz) on 2026-12-19 (commit [`9bf6b0f`](https://github.com/castorini/pyserini/commit/9bf6b0f298f7a3f06f52c1ee9ba597a3e4d5aa63))
+ Results reproduced by [@Gurpreet-pixel-hue](https://github.com/Gurpreet-pixel-hue) on 2026-12-23 (commit [`9bf6b0f`](https://github.com/castorini/pyserini/commit/9bf6b0f298f7a3f06f52c1ee9ba597a3e4d5aa63))
+ Results reproduced by [@hosein-fanai](https://github.com/hosein-fanai) on 2026-12-24 (commit [`9bf6b0f`](https://github.com/castorini/pyserini/commit/9bf6b0f298f7a3f06f52c1ee9ba597a3e4d5aa63))
+ Results reproduced by [@nir1r7](https://github.com/nir1r7) on 2026-12-24 (commit [`9bf6b0f`](https://github.com/castorini/pyserini/commit/9bf6b0f298f7a3f06f52c1ee9ba597a3e4d5aa63))
+ Results reproduced by [@Barbod1380](https://github.com/Barbod1380) on 2026-12-24 (commit [`9bf6b0f`](https://github.com/castorini/pyserini/commit/9bf6b0f298f7a3f06f52c1ee9ba597a3e4d5aa63))
+ Results reproduced by [@aboodsalman](https://github.com/aboodsalman) on 2026-12-25 (commit [`9bf6b0f`](https://github.com/castorini/pyserini/commit/9bf6b0f298f7a3f06f52c1ee9ba597a3e4d5aa63))
+ Results reproduced by [@Med-NCoding](https://github.com/Med-NCoding) on 2026-12-26 (commit [`9bf6b0f`](https://github.com/castorini/pyserini/commit/9bf6b0f298f7a3f06f52c1ee9ba597a3e4d5aa63))
+ Results reproduced by [@defAaron](https://github.com/defAaron) on 2026-12-27 (commit [`8c77604`](https://github.com/castorini/pyserini/commit/8c776043ca4492a08adc7792a70799a01f431b35))
+ Results reproduced by [@David-mXu](https://github.com/David-mXu) on 2026-12-28 (commit [`9bf6b0f`](https://github.com/castorini/pyserini/commit/9bf6b0f298f7a3f06f52c1ee9ba597a3e4d5aa63))
+ Results reproduced by [@amitkuma-1234](https://github.com/amitkuma-1234) on 2026-12-30 (commit [`9bf6b0f`](https://github.com/castorini/pyserini/commit/9bf6b0f298f7a3f06f52c1ee9ba597a3e4d5aa63))
+ Results reproduced by [@ahmedalashii](https://github.com/ahmedalashii) on 2026-12-31 (commit [`e3b5169`](https://github.com/castorini/pyserini/commit/e3b51699bcc9db538eeda406fe2130491fb8728e))
