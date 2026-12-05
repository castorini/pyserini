import unittest
import warnings

from pyserini.encode.__main__ import _warn_if_document_fp16_is_ignored


class _DocumentEncoderWithFp16:
    def encode(self, texts, fp16=False):
        return texts, fp16


class _DocumentEncoderWithoutFp16:
    def encode(self, texts):
        return texts


class _DocumentEncoderWithKwargs:
    def encode(self, texts, **kwargs):
        return texts


class DocumentFp16FlagTests(unittest.TestCase):
    def test_document_encoder_warning_uses_encode_signature(self):
        with self.assertWarnsRegex(UserWarning, "document encoder"):
            _warn_if_document_fp16_is_ignored(_DocumentEncoderWithoutFp16(), True)
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            _warn_if_document_fp16_is_ignored(_DocumentEncoderWithFp16(), True)
        self.assertFalse(caught)
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            _warn_if_document_fp16_is_ignored(_DocumentEncoderWithKwargs(), True)
        self.assertTrue(caught)

        class Qwen3DocumentEncoder:
            def encode(self, texts, **kwargs):
                return texts

        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            _warn_if_document_fp16_is_ignored(Qwen3DocumentEncoder(), True)
        self.assertFalse(caught)


if __name__ == "__main__":
    unittest.main()
