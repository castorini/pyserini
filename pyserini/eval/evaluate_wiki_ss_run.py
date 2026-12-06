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
The score is printed as a trec_eval aggregate line, the format the 2CR runner reads.
"""

import argparse
from collections import defaultdict

from datasets import load_dataset

from pyserini.eval.evaluate_dpr_retrieval import SimpleTokenizer, has_answers


def evaluate_wiki_ss_run(run_file, k):
    queries = load_dataset('Tevatron/wiki-ss-nq', split='test')
    answers = dict(zip(map(str, queries['query_id']), queries['answers']))
    corpus = load_dataset('Tevatron/wiki-ss-corpus', split='train').select_columns(['docid', 'text'])
    docid_to_idx = {str(docid): idx for idx, docid in enumerate(corpus['docid'])}

    ranked_docids = defaultdict(list)
    with open(run_file) as f:
        for line in f:
            qid, _, docid = line.split()[:3]
            ranked_docids[qid].append(docid)

    tokenizer = SimpleTokenizer()
    answered = sum(
        any(has_answers(corpus[docid_to_idx[docid]]['text'], answers[qid], tokenizer)
            for docid in docids[:k] if docid in docid_to_idx)
        for qid, docids in ranked_docids.items())
    return answered / len(ranked_docids)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Evaluate top-k answer accuracy of a Wiki-SS-NQ run.')
    parser.add_argument('--run-file', type=str, required=True, help='Run file in TREC format.')
    parser.add_argument('--k', type=int, default=1, help='Number of top-ranked screenshots to check for an answer.')
    args = parser.parse_args()

    print(f'Top-{args.k}\tall\t{evaluate_wiki_ss_run(args.run_file, args.k):.4f}')
