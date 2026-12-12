"""Extract the shared AToMiC validation image queries without re-encoding pixels."""

import argparse
import json
from pathlib import Path

from datasets import Image, load_dataset

from pyserini.search import get_topics


def prepare_images(rows, image_ids, directory):
    directory.mkdir(parents=True, exist_ok=True)
    missing = set(image_ids)
    topics = {}
    for row in rows:
        image_id = row['image_id']
        if image_id not in missing:
            continue
        path = directory / image_id
        path.write_bytes(row['image']['bytes'])
        topics[image_id] = {'title': str(path.resolve())}
        missing.remove(image_id)
        if not missing:
            break

    if missing:
        raise ValueError(f'Missing {len(missing)} validation images, including {min(missing)}')
    (directory / 'topics.json').write_text(json.dumps(topics))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dataset', default='TREC-AToMiC/AToMiC-Images-v0.2',
                        help='Hugging Face dataset or local directory of its Parquet shards.')
    args = parser.parse_args()

    topics = get_topics('atomic.validation.image.ViT-L-14.laion2b_s32b_b82k')
    dataset = load_dataset(args.dataset, split='train', streaming=True, columns=['image_id', 'image'])
    prepare_images(dataset.cast_column('image', Image(decode=False)), topics, Path('collections/atomic-images'))
