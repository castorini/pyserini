#
# Pyserini: Reproducible IR research with sparse and dense representations
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
# http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
#

import tarfile
import tempfile
import unittest
from pathlib import Path
from urllib.request import urlretrieve

from pyserini.analysis import Analyzer, JAnalyzer, JAnalyzerUtils, get_lucene_analyzer
from pyserini.search.lucene import LuceneSearcher


class TestAnalyzers(unittest.TestCase):
    def test_different_analyzers_are_different(self):
        tmp = Path(self.enterContext(tempfile.TemporaryDirectory()))
        index_url = 'https://github.com/castorini/anserini-data/raw/master/CACM/lucene9-index.cacm.tar.gz'
        archive = tmp / 'index.tar.gz'
        urlretrieve(index_url, archive)
        with tarfile.open(archive) as tarball:
            tarball.extractall(tmp, filter='data')

        searcher = LuceneSearcher(str(tmp / 'lucene9-index.cacm'))
        self.addCleanup(searcher.close)

        searcher.set_analyzer(get_lucene_analyzer(stemming=False))
        hits_first = searcher.search('information retrieval')
        searcher.set_analyzer(get_lucene_analyzer())
        hits_second = searcher.search('information retrieval')

        self.assertNotEqual(
            [(hit.docid, hit.score) for hit in hits_first],
            [(hit.docid, hit.score) for hit in hits_second],
        )

    def test_analyze_with_analyzer(self):
        analyzer = get_lucene_analyzer(stemming=False)
        self.assertIsInstance(analyzer, JAnalyzer)
        query = 'information retrieval'
        only_tokenization = JAnalyzerUtils.analyze(analyzer, query)
        token_list = list(only_tokenization.toArray())
        self.assertEqual(token_list, ['information', 'retrieval'])

    def test_analysis(self):
        text = 'City buses are running on time.'

        # Default is Porter stemmer
        analyzer = Analyzer(get_lucene_analyzer())
        self.assertTrue(isinstance(analyzer, Analyzer))
        tokens = analyzer.analyze(text)
        self.assertEqual(tokens, ['citi', 'buse', 'run', 'time'])

        # Specify Porter stemmer explicitly
        analyzer = Analyzer(get_lucene_analyzer(stemmer='porter'))
        self.assertTrue(isinstance(analyzer, Analyzer))
        tokens = analyzer.analyze(text)
        self.assertEqual(tokens, ['citi', 'buse', 'run', 'time'])

        # Specify Krovetz stemmer explicitly
        analyzer = Analyzer(get_lucene_analyzer(stemmer='krovetz'))
        self.assertTrue(isinstance(analyzer, Analyzer))
        tokens = analyzer.analyze(text)
        self.assertEqual(tokens, ['city', 'bus', 'running', 'time'])

        # No stemming
        analyzer = Analyzer(get_lucene_analyzer(stemming=False))
        self.assertTrue(isinstance(analyzer, Analyzer))
        tokens = analyzer.analyze(text)
        self.assertEqual(tokens, ['city', 'buses', 'running', 'time'])

        # No stopword filter, no stemming
        analyzer = Analyzer(get_lucene_analyzer(stemming=False, stopwords=False))
        self.assertTrue(isinstance(analyzer, Analyzer))
        tokens = analyzer.analyze(text)
        self.assertEqual(tokens, ['city', 'buses', 'are', 'running', 'on', 'time'])

        # No stopword filter, with stemming
        analyzer = Analyzer(get_lucene_analyzer(stemming=True, stopwords=False))
        self.assertTrue(isinstance(analyzer, Analyzer))
        tokens = analyzer.analyze(text)
        self.assertEqual(tokens, ['citi', 'buse', 'ar', 'run', 'on', 'time'])

        # HuggingFace analyzer, with bert wordpiece tokenizer
        analyzer = Analyzer(get_lucene_analyzer(language='hgf_tokenizer', huggingFaceTokenizer='bert-base-uncased'))
        self.assertTrue(isinstance(analyzer, Analyzer))
        tokens = analyzer.analyze('This tokenizer generates wordpiece tokens')
        self.assertEqual(tokens, ['this', 'token', '##izer', 'generates', 'word', '##piece', 'token', '##s'])

    def test_compute_document_vector(self):
        text1 = 'City buses are running on time.'

        analyzer = Analyzer(get_lucene_analyzer())
        self.assertEqual(analyzer.compute_document_vector(text1), {'citi': 1, 'buse': 1, 'run': 1, 'time': 1})

        analyzer = Analyzer(get_lucene_analyzer(stemmer='porter'))
        self.assertEqual(analyzer.compute_document_vector(text1), {'citi': 1, 'buse': 1, 'run': 1, 'time': 1})

        analyzer = Analyzer(get_lucene_analyzer(stemmer='krovetz'))
        self.assertEqual(analyzer.compute_document_vector(text1), {'city': 1, 'bus': 1, 'running': 1, 'time': 1})

        analyzer = Analyzer(get_lucene_analyzer(stemming=False))
        self.assertEqual(analyzer.compute_document_vector(text1), {'city': 1, 'buses': 1, 'running': 1, 'time': 1})

        analyzer = Analyzer(get_lucene_analyzer(stemming=False, stopwords=False))
        self.assertEqual(analyzer.compute_document_vector(text1), {'city': 1, 'buses': 1, 'are': 1, 'running': 1, 'on': 1, 'time': 1})

        analyzer = Analyzer(get_lucene_analyzer(stemming=True, stopwords=False))
        self.assertEqual(analyzer.compute_document_vector(text1), {'citi': 1, 'buse': 1, 'ar': 1, 'run': 1, 'on': 1, 'time': 1})

        text2 = 'one plus one plus one is equal to two plus one'

        analyzer = Analyzer(get_lucene_analyzer())
        self.assertEqual(analyzer.compute_document_vector(text2), {'equal': 1, 'on': 4, 'plu': 3, 'two': 1})

        hgf_text = 'This tokenizer generates wordpiece tokens'

        analyzer = Analyzer(get_lucene_analyzer(language="hgf_tokenizer", huggingFaceTokenizer="bert-base-uncased"))
        self.assertEqual(analyzer.compute_document_vector(hgf_text), {'this': 1, 'token': 2, '##izer': 1, 'generates': 1, 'word': 1, '##piece': 1, '##s': 1})

    def test_invalid_analyzer_wrapper(self):
        # Invalid JAnalyzer, make sure we get an exception.
        with self.assertRaises(TypeError):
            Analyzer('str')

    def test_invalid_analysis(self):
        # Invalid configuration, make sure we get an exception.
        with self.assertRaises(ValueError):
            Analyzer(get_lucene_analyzer('blah'))


if __name__ == '__main__':
    unittest.main()
