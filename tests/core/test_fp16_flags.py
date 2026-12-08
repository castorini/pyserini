import unittest
import warnings
from unittest.mock import patch

from pyserini.search.faiss import __main__ as faiss_main


class _FakeEncoder:
    def __init__(self, **kwargs):
        self.kwargs = kwargs


class QueryFp16FlagTests(unittest.TestCase):
    def test_query_encoder_warns_when_fp16_is_ignored(self):
        with patch.dict(
            faiss_main.query_encoder_class_map, {"auto": _FakeEncoder}, clear=False
        ):
            with self.assertWarnsRegex(UserWarning, "not implemented"):
                result = faiss_main.init_query_encoder(
                    "dummy",
                    "auto",
                    None,
                    "topics",
                    None,
                    "cpu",
                    None,
                    "cls",
                    False,
                    None,
                    fp16=True,
                )
        self.assertTrue(result.kwargs["fp16"])

    def test_supported_query_encoder_does_not_warn(self):
        with patch.dict(
            faiss_main.query_encoder_class_map, {"qwen3": _FakeEncoder}, clear=False
        ):
            with warnings.catch_warnings(record=True) as caught:
                warnings.simplefilter("always")
                faiss_main.init_query_encoder(
                    "dummy",
                    "qwen3",
                    None,
                    "topics",
                    None,
                    "cpu",
                    None,
                    "cls",
                    False,
                    None,
                    fp16=True,
                )
        self.assertFalse(
            [warning for warning in caught if "not implemented" in str(warning.message)]
        )

    def test_inferred_qwen3_preserves_existing_configuration(self):
        with patch.dict(
            faiss_main.query_encoder_class_map, {"qwen3": _FakeEncoder}, clear=True
        ):
            result = faiss_main.init_query_encoder(
                "qwen3-model",
                None,
                None,
                "topics",
                None,
                "cpu",
                256,
                "cls",
                False,
                None,
                fp16=True,
            )
        self.assertNotIn("max_length", result.kwargs)
        self.assertNotIn("explicit_truncate", result.kwargs)


if __name__ == "__main__":
    unittest.main()
