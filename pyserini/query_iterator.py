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

import json
import os
import tarfile
from abc import ABC, abstractmethod
from enum import Enum, unique
from pathlib import Path
from urllib.error import HTTPError, URLError

from pyserini.external_query_info import KILT_QUERY_INFO
from pyserini.search import get_topics, load_topics_from_file
from pyserini.util import download_url, get_cache_home


@unique
class TopicsFormat(Enum):
    DEFAULT = 'default'
    KILT = 'kilt'
    Multimodal = 'multimodal'
    MBEIR = 'mbeir'
    RAW_JSONL = 'raw_jsonl'


class QueryIterator(ABC):

    PREDEFINED_ORDER = {
        'msmarco-doc-dev',
        'msmarco-doc-test',
        'msmarco-passage-dev-subset',
        'msmarco-passage-test-subset',
    }

    def __init__(self, topics: dict, order: list = None):
        if order:
            self.order = order
        else:
            try:
                self.order = sorted(topics.keys())
            except:
                # if not all topic ids are integers neither are all string,
                # sort them by string representation
                self.order = sorted(topics.keys(), key=str)

        self.topics = topics

    @abstractmethod
    def get_query(self, id_):
        raise NotImplementedError()

    @classmethod
    @abstractmethod
    def from_topics(cls, topics_path: str):
        raise NotImplementedError()

    def __iter__(self):
        for id_ in self.order:
            yield id_, self.get_query(id_)

    def __len__(self):
        return len(self.topics.keys())

    @staticmethod
    def get_predefined_order(topics_path: str):
        order = None
        normalized_path = Path(topics_path).stem  # get filename w/o extension
        normalized_path = normalized_path.replace('_', '-')

        if normalized_path in QueryIterator.PREDEFINED_ORDER:
            # Lazy import:
            from pyserini.query_iterator_order_info import QUERY_IDS

            order = QUERY_IDS[normalized_path]
        return order


class DefaultQueryIterator(QueryIterator):

    def get_query(self, id_):
        return self.topics[id_].get('title')

    @classmethod
    def from_topics(cls, topics_path: str):
        if os.path.exists(topics_path):
            if topics_path.endswith('.json'):
                with open(topics_path, 'r') as f:
                    topics = json.load(f)
            elif 'beir' in topics_path:
                topics = load_topics_from_file(topics_path, 'io.anserini.search.topicreader.TsvStringTopicReader')
            elif 'cacm' in topics_path:
                topics = load_topics_from_file(topics_path, 'io.anserini.search.topicreader.CacmTopicReader')
            # If extension is tsv or txt we just assume file contains (qid, query) pairs.
            elif (
                topics_path.endswith('.tsv')
                or topics_path.endswith('.tsv.gz')
                or topics_path.endswith('.txt')
                or topics_path.endswith('.txt.gz')
            ):
                try:
                    topics = load_topics_from_file(topics_path, 'io.anserini.search.topicreader.TsvIntTopicReader')
                except ValueError as e:
                    topics = load_topics_from_file(topics_path, 'io.anserini.search.topicreader.TsvStringTopicReader')
            elif topics_path.endswith('.trec'):
                topics = load_topics_from_file(topics_path, 'io.anserini.search.topicreader.TrecTopicReader')
            elif topics_path.endswith('.jsonl'):
                topics = load_topics_from_file(topics_path, 'io.anserini.search.topicreader.JsonStringTopicReader')
            else:
                raise NotImplementedError(f'Not sure how to parse {topics_path}. Please specify the file extension.')
        else:
            topics = get_topics(topics_path)
        if not topics:
            raise FileNotFoundError(f'Topic {topics_path} Not Found')
        order = QueryIterator.get_predefined_order(topics_path)
        return cls(topics, order)


class KiltQueryIterator(QueryIterator):

    ENT_START_TOKEN = "[START_ENT]"
    ENT_END_TOKEN = "[END_ENT]"

    def get_query(self, id_):
        datapoint = self.topics[id_]
        query = (
            datapoint["input"]
            .replace(KiltQueryIterator.ENT_START_TOKEN, "")
            .replace(KiltQueryIterator.ENT_END_TOKEN, "")
            .strip()
        )
        return query

    @classmethod
    def from_topics(cls, topics_path: str):
        topics = {}
        order = []
        if not os.path.exists(topics_path):
            # Download if necessary:
            topics_path = cls.download_kilt_topics(topics_path)
        with open(topics_path, 'r') as f:
            for line in f:
                datapoint = json.loads(line)
                topics[datapoint["id"]] = datapoint
                order.append(datapoint["id"])
        return cls(topics, order)

    @classmethod
    def download_kilt_topics(cls, task: str, force=False):
        if task not in KILT_QUERY_INFO:
            raise ValueError(f'Unrecognized query name {task}')
        task = KILT_QUERY_INFO[task]
        md5 = task['md5']
        save_dir = os.path.join(get_cache_home(), 'queries')
        if not os.path.exists(save_dir):
            os.makedirs(save_dir)
        for url in task['urls']:
            try:
                return download_url(url, save_dir, force=force, md5=md5)
            except (HTTPError, URLError) as e:
                print(f'Unable to download encoded query at {url}, trying next URL...')
        raise ValueError(f'Unable to download encoded query at any known URLs.')


class MultimodalQueryIterator(QueryIterator):
    def get_query(self, id_):
        """Prepare multimodal query, assume the file is placed near by the topic file."""
        query_path = os.path.join(self.topic_dir, self.topics[id_].get('path', ''))
        if not os.path.exists(query_path):
            raise FileNotFoundError(f'Query file for ID {id_} not found at {query_path}')
        return query_path

    @classmethod
    def from_topics(cls, topics_path: str):
        if os.path.exists(topics_path):
            if topics_path.endswith('.jsonl'):
                topics = load_topics_from_file(topics_path, 'io.anserini.search.topicreader.JsonStringTopicReader')
            else:
                raise NotImplementedError(f'Not sure how to parse {topics_path}. Please specify the file extension.')
        else:
            topics = get_topics(topics_path)
        if not topics:
            raise FileNotFoundError(f'Topic {topics_path} Not Found')
        order = QueryIterator.get_predefined_order(topics_path)
        cls.topic_dir = os.path.dirname(topics_path)
        return cls(topics, order)


class MBEIRQueryIterator(QueryIterator):
    def __init__(self, topics: dict, order: list = None, topic_dir: str = None):
        super().__init__(topics, order)
        self.topic_dir = topic_dir

    def get_query(self, id_):
        """Extract qid, query_txt, query_img_path, query_modality, pos_cand_list from M-BEIR query format"""
        topic = self.topics[id_]

        query_txt = topic.get('query_txt', '')
        if query_txt is None or query_txt == 'null':
            query_txt = ''

        query_img_path = topic.get('query_img_path')
        if query_img_path is None or query_img_path == 'null' or query_img_path == '':
            query_img_path = None
        else:
            query_img_path = os.path.join(self.topic_dir, query_img_path)
            if not os.path.exists(query_img_path):
                raise FileNotFoundError(f'Query image for ID {id_} not found at {query_img_path}')

        query_data = {
            'instr_file': topic['instr_file'],
            'qid': topic.get('qid', id_),
            'query_txt': query_txt,
            'query_img_path': query_img_path,
            'query_modality': topic.get('query_modality', 'text'),
        }

        return query_data

    @classmethod
    def from_topics(cls, topics_path: str):
        """Load M-BEIR topics from JSONL file"""

        instruction_files = {
            'cirr-task7': 'cirr_task7_instr.yaml',
            'edis-task2': 'edis_task2_instr.yaml',
            'fashion200k-task0': 'fashion200k_task0_instr.yaml',
            'fashion200k-task3': 'fashion200k_task3_instr.yaml',
            'fashioniq-task7': 'fashioniq_task7_instr.yaml',
            'infoseek-task6': 'infoseek_task6_instr.yaml',
            'infoseek-task8': 'infoseek_task8_instr.yaml',
            'mscoco-task0': 'mscoco_task0_instr.yaml',
            'mscoco-task3': 'mscoco_task3_instr.yaml',
            'nights-task4': 'nights_task4_instr.yaml',
            'oven-task6': 'oven_task6_instr.yaml',
            'oven-task8': 'oven_task8_instr.yaml',
            'visualnews-task0': 'visualnews_task0_instr.yaml',
            'visualnews-task3': 'visualnews_task3_instr.yaml',
            'webqa-task1': 'webqa_task1_instr.yaml',
            'webqa-task2': 'webqa_task2_instr.yaml',
        }
        topic_id = os.path.basename(topics_path).removeprefix('topics.').removesuffix('.jsonl')
        task = topic_id.removeprefix('mbeir-').removesuffix('.test')
        instr_file = instruction_files.get(task)
        if instr_file is None:
            # Legacy names use underscores. Check the filename before the parent directories.
            directory = os.path.dirname(topics_path)
            for path_part in (topic_id, directory):
                instr_file = next(
                    (
                        filename
                        for filename in instruction_files.values()
                        if filename.removesuffix('_instr.yaml') in path_part
                    ),
                    None,
                )
                if instr_file is not None:
                    break

        if not os.path.exists(
            topics_path
        ):  # try to get topics from topics_mapping registry
            try:
                topics = get_topics(topics_path)
                if not topics:
                    raise FileNotFoundError(f'Topic {topics_path} Not Found')

                for topic_id in topics:
                    topics[topic_id]["instr_file"] = instr_file

                cache_dir = get_cache_home()
                images_dir = os.path.join(cache_dir, 'mbeir_images')

                if not os.path.exists(images_dir):
                    query_images_and_instructions_url = "https://huggingface.co/datasets/castorini/prebuilt-indexes-m-beir/resolve/main/mbeir_query_images_and_instructions.tar.gz"
                    tar_path = os.path.join(
                        cache_dir, 'mbeir_query_images_and_instructions.tar.gz'
                    )

                    try:
                        download_url(
                            query_images_and_instructions_url, cache_dir, force=False
                        )
                        with tarfile.open(tar_path, 'r:gz') as tar:
                            tar.extractall(cache_dir, filter='data')
                    except Exception as e:
                        raise Exception(f"Could not download default instructions: {e}")

                order = list(topics.keys())
                return cls(topics, order, cache_dir)

            except (ValueError, FileNotFoundError):
                raise FileNotFoundError(f'Topic {topics_path} Not Found')

        topics = {}
        order = []
        with open(topics_path, 'r') as f:
            for line in f:
                data = json.loads(line)
                try:
                    topic_id = data['qid']
                    data['instr_file'] = instr_file
                    topics[topic_id] = data
                    order.append(topic_id)
                except Exception as e:
                    raise ValueError(f'Error processing topic with qid {topic_id}: {e}')

        if not topics:
            raise ValueError(f'No topics found in {topics_path}')

        topic_dir = os.path.dirname(topics_path)
        return cls(topics, order, topic_dir)


class RawJSONLQueryIterator(QueryIterator):
    def get_query(self, id_):
        topic = self.topics[id_]
        return {"qid": id_, "query": topic["query"]}

    @classmethod
    def from_topics(cls, topics_path: str):
        if os.path.exists(topics_path):
            topics = {}
            order = []
            with open(topics_path, 'r') as f:
                for line in f:
                    data = json.loads(line)
                    for key in ['id', 'qid', 'query_id', "_id"]:
                        if key in data:
                            id_key = key
                            break
                    else:
                        raise ValueError(f"No valid key found in {topics_path} to identify the query id")
                    topics[data[id_key]] = data
                    order.append(data[id_key])
        else:
            topics = get_topics(topics_path)
            if not topics:
                raise FileNotFoundError(f'Topic path or alias {topics_path} not found')
            order = list(topics.keys())
        return cls(topics, order)

def get_query_iterator(topics_path: str, topics_format: TopicsFormat):
    mapping = {
        TopicsFormat.DEFAULT: DefaultQueryIterator,
        TopicsFormat.KILT: KiltQueryIterator,
        TopicsFormat.Multimodal: MultimodalQueryIterator,
        TopicsFormat.MBEIR: MBEIRQueryIterator,
        TopicsFormat.RAW_JSONL: RawJSONLQueryIterator,
    }
    return mapping[topics_format].from_topics(topics_path)
