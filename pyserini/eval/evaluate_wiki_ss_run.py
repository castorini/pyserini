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

"""Top-k answer accuracy of a Wiki-SS-NQ run.

A query counts as answered if the text of any of its top-k retrieved screenshots contains an answer.
Screenshot text is read from the 'wiki-ss' prebuilt Lucene index, so the screenshot corpus is not needed.
The score is printed as a trec_eval aggregate line, the format the 2CR runner reads.
"""

import argparse
import json
from collections import defaultdict

from datasets import load_dataset

from pyserini.eval.evaluate_dpr_retrieval import SimpleTokenizer, has_answers
from pyserini.search.lucene import LuceneSearcher


def evaluate_wiki_ss_run(run_file, k):
    queries = load_dataset('Tevatron/wiki-ss-nq', split='test')
    answers = dict(zip(map(str, queries['query_id']), queries['answers']))
    searcher = LuceneSearcher.from_prebuilt_index('wiki-ss')

    ranked_docids = defaultdict(list)
    with open(run_file) as f:
        for line in f:
            qid, _, docid = line.split()[:3]
            ranked_docids[qid].append(docid)

    tokenizer = SimpleTokenizer()
    answered = 0
    for qid, docids in ranked_docids.items():
        docs = filter(None, map(searcher.doc, docids[:k]))
        answered += any(has_answers(json.loads(doc.raw())['contents'], answers[qid], tokenizer) for doc in docs)
    return answered / len(ranked_docids)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Evaluate top-k answer accuracy of a Wiki-SS-NQ run.')
    parser.add_argument('--run-file', type=str, required=True, help='Run file in TREC format.')
    parser.add_argument('--k', type=int, default=1, help='Number of top-ranked screenshots to check for an answer.')
    args = parser.parse_args()

    print(f'Top-{args.k}\tall\t{evaluate_wiki_ss_run(args.run_file, args.k):.4f}')
