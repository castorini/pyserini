"""Extract the shared AToMiC validation image queries without re-encoding pixels."""

import argparse

from importlib import import_module

_atomic_images = import_module('pyserini.2cr._atomic_images')
prepare_images = _atomic_images.prepare_images


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dataset', default=_atomic_images.IMAGE_DATASET,
                        help='Hugging Face dataset or local directory of its Parquet shards.')
    args = parser.parse_args()
    _atomic_images.prepare_validation_images(args.dataset)
