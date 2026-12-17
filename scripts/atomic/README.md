# AToMiC query preparation

For live retrieval, follow the [reproduction guide](../../docs/experiments-atomic-ViT-L-14.laion2b_s32b_b82k.md).
Live image-to-text 2CR prepares the query images automatically on first use. To prepare them separately, run `python -m scripts.atomic.prepare_images` from the repository root.

## Check live embeddings against the cache

Run this sample from the repository root. It compares the first 16 text topics in query ID order.
For image queries, set `image = True` after preparing the validation images.
The cache uses text as the lookup key for text topics and the original image ID for image topics.

```python
from itertools import islice

import numpy as np

from pyserini.encode import AtomicQueryEncoder, QueryEncoder
from pyserini.query_iterator import DefaultQueryIterator

model = 'ViT-L-14.laion2b_s32b_b82k'
image = False
topics = 'collections/atomic-images/topics.json' if image else f'atomic.validation.text.{model}'
source = 'v0.2-image' if image else 'v0.2.1-text'
queries = list(islice(DefaultQueryIterator.from_topics(topics), 16))
cached = QueryEncoder.load_encoded_queries(f'atomic-{source}-{model}-validation')
reference = np.stack([cached.encode(qid if image else title) for qid, title in queries])
encoder = AtomicQueryEncoder(model, multimodal=image)
live = encoder.encode_batch([title for _, title in queries])
np.testing.assert_allclose(np.linalg.norm(live, axis=1), 1, atol=1e-6)
cosines = (reference * live).sum(axis=1) / np.linalg.norm(reference, axis=1)
for (qid, _), score in zip(queries, cosines):
    print(qid, score)
```

## Check one image without the full collection

The public [TREC 2023 image queries](https://huggingface.co/datasets/TREC-AToMiC/TREC-2023-Image-to-Text) include one AToMiC validation image.
To check its embedding, set `image = True` in the sample above and replace the `queries = ...` line with the following code.
Use a separate directory so the single query cannot be mistaken for a full 2CR input.

```python
from pathlib import Path

from datasets import Image, load_dataset

from scripts.atomic.prepare_images import prepare_images

rows = load_dataset('TREC-AToMiC/TREC-2023-Image-to-Text', split='train')
directory = Path('collections/atomic-sample')
prepare_images(rows.cast_column('image', Image(decode=False)),
               ['0dc1f25d-d932-3039-9b5c-777bb0730f06'], directory)
queries = list(DefaultQueryIterator.from_topics(str(directory / 'topics.json')))
```

## Converting cached embeddings

To rebuild a cache from the [original NumPy topic embeddings](https://huggingface.co/datasets/TREC-AToMiC/AToMiC-Baselines/tree/main/topics), extract the topic archive under `scripts/atomic` and run

```bash
cd scripts/atomic
mkdir -p output_dir
python convert_embeddings.py --encode-type text --inputs ViT-L-14.laion2b_s32b_b82k.text.validation --topics-output output_dir/ --embeddings-output output_dir/
```
