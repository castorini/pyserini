import importlib
import subprocess
import unittest
from contextlib import redirect_stdout
from io import StringIO
from unittest.mock import patch


base = importlib.import_module('pyserini.2cr._base')
miracl = importlib.import_module('pyserini.2cr.miracl')


class TestMiracl(unittest.TestCase):
    def test_fusion_failure_propagates(self):
        with redirect_stdout(StringIO()), patch.object(base.os.path, 'exists', return_value=False), \
                patch.object(base, 'run_command', side_effect=subprocess.CalledProcessError(1, 'fusion')) as retrieve, \
                patch.object(base, 'run_eval_and_return_metric') as evaluate:
            with self.assertRaises(subprocess.CalledProcessError):
                base.run_conditions('miracl', miracl.get_run_command, miracl.format_run_command,
                                    condition='bm25-mdpr-tied-pft-msmarco-hybrid.ar')
        retrieve.assert_called_once()
        self.assertTrue(retrieve.call_args.kwargs['check'])
        command = retrieve.call_args.args[0]
        self.assertIn('run.miracl.bm25.ar.train.txt', command)
        self.assertIn('run.miracl.mdpr-tied-pft-msmarco.ar.train.txt', command)
        self.assertNotIn('.top', command)
        evaluate.assert_not_called()
