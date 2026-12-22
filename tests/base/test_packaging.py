"""Packaging check: modules documented as `python -m pyserini.demo.*` and the
templates they render must be part of the built wheel. Without
pyserini/demo/__init__.py, setuptools (namespaces = false) drops the whole
directory and the documented command fails with ModuleNotFoundError after
`pip install pyserini`."""

import subprocess
import sys
import unittest
import zipfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]

# Same entry point pip uses; stale egg-info would make setuptools reuse an old file list
_BUILD_WHEEL = (
    "import sys; from setuptools import build_meta; "
    "print(build_meta.build_wheel(sys.argv[1]))"
)


class TestPackaging(unittest.TestCase):
    def test_wheel_ships_demo_modules_and_templates(self):
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            out = subprocess.run(
                [sys.executable, '-c', _BUILD_WHEEL, tmp],
                cwd=REPO_ROOT, check=True, capture_output=True, text=True,
            )
            wheel = Path(tmp) / out.stdout.strip().splitlines()[-1]
            names = set(zipfile.ZipFile(wheel).namelist())
        for expected in [
            'pyserini/demo/__init__.py',
            'pyserini/demo/acl.py',
            'pyserini/demo/atomic.py',
            'pyserini/demo/miracl.py',
            'pyserini/demo/templates/acl.html',
            'pyserini/demo/templates/atomic.html',
            'pyserini/demo/templates/miracl.html',
            'pyserini/demo/templates/assets/acl-logo.svg',
        ]:
            self.assertIn(expected, names)


if __name__ == '__main__':
    unittest.main()
