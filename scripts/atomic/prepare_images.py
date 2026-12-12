"""Extract the shared AToMiC validation image queries without re-encoding pixels."""

import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from datasets import Image, load_dataset

from pyserini.search import get_topics


def prepare_images(rows, image_ids, directory):
    directory = directory.resolve()
    directory.mkdir(parents=True, exist_ok=True)
    missing = set(image_ids)
    topics = {}
    with TemporaryDirectory(dir=directory) as tmp:
        staging = Path(tmp)
        for row in rows:
            image_id = row['image_id']
            if image_id not in missing:
                continue
            data = row['image']['bytes']
            if not data:
                raise ValueError(f'Missing image bytes for {image_id}')
            (staging / image_id).write_bytes(data)
            topics[image_id] = {'title': str(directory / image_id)}
            missing.remove(image_id)
            if not missing:
                break

        if missing:
            raise ValueError(f'Missing {len(missing)} validation images, including {min(missing)}')

        # A failed stream must leave a previously prepared validation set usable.
        manifest = staging / 'topics.json'
        manifest.write_text(json.dumps(topics))
        for image_id in topics:
            (staging / image_id).replace(directory / image_id)
        manifest.replace(directory / 'topics.json')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dataset', default='TREC-AToMiC/AToMiC-Images-v0.2',
                        help='Hugging Face dataset or local directory of its Parquet shards.')
    args = parser.parse_args()

    topics = get_topics('atomic.validation.image.ViT-L-14.laion2b_s32b_b82k')
    dataset = load_dataset(args.dataset, split='train', streaming=True, columns=['image_id', 'image'])
    prepare_images(dataset.cast_column('image', Image(decode=False)), topics, Path('collections/atomic-images'))
