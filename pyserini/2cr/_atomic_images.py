"""Extract the shared AToMiC validation image queries without re-encoding pixels."""

import json
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

from tqdm import tqdm


IMAGE_QUERY_DIRECTORY = Path('collections/atomic-images')
IMAGE_QUERY_TOPICS = IMAGE_QUERY_DIRECTORY / 'topics.json'
IMAGE_DATASET = 'TREC-AToMiC/AToMiC-Images-v0.2'
IMAGE_QUERY_COUNT = 16131


def image_queries_ready(directory=IMAGE_QUERY_DIRECTORY):
    """Check that the manifest and all query images can be read locally."""
    try:
        topics = json.loads((directory / 'topics.json').read_text(encoding='utf-8'))
        if not isinstance(topics, dict) or len(topics) != IMAGE_QUERY_COUNT:
            return False
        for topic in topics.values():
            path = Path(topic['title'])
            if not path.is_file():
                return False
            with path.open('rb') as image:
                if not image.read(1):
                    return False
    except (OSError, ValueError, TypeError, KeyError):
        return False
    return True


def prepare_images(rows, image_ids, directory, *, show_progress=False):
    directory = directory.resolve()
    directory.mkdir(parents=True, exist_ok=True)
    missing = set(image_ids)
    topics = {}
    with TemporaryDirectory(dir=directory) as tmp, tqdm(
        total=len(missing), desc='Extracting AToMiC query images', unit='image', disable=not show_progress,
    ) as progress:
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
            progress.update()
            if not missing:
                break

        if missing:
            raise ValueError(f'Missing {len(missing)} validation images, including {min(missing)}')

        # A failed stream must leave a previously prepared validation set usable.
        manifest = staging / 'topics.json'
        manifest.write_text(json.dumps(topics), encoding='utf-8')
        for image_id in topics:
            (staging / image_id).replace(directory / image_id)
        manifest.replace(directory / 'topics.json')


def _hub_image_rows(image_ids):
    from huggingface_hub import HfApi, HfFileSystem
    from pyarrow.parquet import ParquetFile

    info = HfApi().dataset_info(IMAGE_DATASET)
    shards = sorted(file.rfilename for file in info.siblings if file.rfilename.startswith('data/train-')
                    and file.rfilename.endswith('.parquet'))

    def read_shard(shard):
        rows = []
        path = f'datasets/{IMAGE_DATASET}@{info.sha}/{shard}'
        # Read row groups directly to avoid the streaming scanner's shutdown issue.
        with HfFileSystem().open(path, 'rb', block_size=128 * 1024) as source:
            parquet = ParquetFile(source)
            for group in range(parquet.num_row_groups):
                ids = parquet.read_row_group(group, columns=['image_id'], use_threads=False).column(0).to_pylist()
                matches = [(i, image_id) for i, image_id in enumerate(ids) if image_id in image_ids]
                if matches:
                    images = parquet.read_row_group(group, columns=['image'], use_threads=False).column(0)
                    rows.extend({'image_id': image_id, 'image': images[i].as_py()} for i, image_id in matches)
        return rows

    workers = 8
    with ThreadPoolExecutor(max_workers=workers) as pool:
        for start in range(0, len(shards), workers):
            for rows in pool.map(read_shard, shards[start:start + workers]):
                yield from rows


def prepare_validation_images(dataset=IMAGE_DATASET, directory=IMAGE_QUERY_DIRECTORY):
    from pyserini.search import get_topics

    topics = get_topics('atomic.validation.image.ViT-L-14.laion2b_s32b_b82k')
    if dataset == IMAGE_DATASET:
        rows = _hub_image_rows(topics)
    else:
        from datasets import Image, load_dataset

        source = load_dataset(dataset, split='train', streaming=True, columns=['image_id', 'image'])
        rows = iter(source.cast_column('image', Image(decode=False)))
    with closing(rows):
        prepare_images(rows, topics, directory, show_progress=True)
