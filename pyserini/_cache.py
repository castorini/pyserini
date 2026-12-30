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

import os


def get_cache_home():
    """
    Resolve the Pyserini cache home.

    Precedence:
    1. PYSERINI_CACHE, if set to a non-empty value.
    2. <cwd>/.cache/pyserini, if <cwd>/.cache already exists.
    3. ~/.cache/pyserini.
    """
    custom_dir = os.environ.get('PYSERINI_CACHE')
    if custom_dir is not None and custom_dir != '':
        return custom_dir

    local_cache = os.path.join(os.getcwd(), '.cache')
    if os.path.isdir(local_cache):
        return os.path.join(local_cache, 'pyserini')

    return os.path.expanduser(os.path.join(f'~{os.path.sep}.cache', 'pyserini'))
