import importlib
import tempfile
import unittest
from argparse import Namespace
from html import unescape
from pathlib import Path


mrtydi = importlib.import_module('pyserini.2cr.mrtydi')


class TestMrtydi(unittest.TestCase):
    def test_report_quotes_run_directory(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / 'report.html'
            mrtydi.generate_report(Namespace(output=str(output), directory='runs with spaces'))
            html = unescape(output.read_text())
            self.assertIn('mrtydi-v1.1-arabic-test', html)
            self.assertIn("'runs with spaces/run.mrtydi.bm25.ar.test.txt'", html)
            self.assertNotIn('$topics', html)
