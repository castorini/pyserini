# Pyserini Known Issues (v2.5.0)

DSE reproductions require the following evaluation, and the script isn't part of the PyPI package:

```bash
python scripts/dse/evaluate_wiki_ss_run.py --run_file runs/run.dse.dse.wiki-ss-nq.txt --k 1
```

Thus, the following does not run successfully:

```bash
python -m pyserini.2cr.dse --all --directory runs/ --print-commands > logs/log.2cr.dse.txt 2>&1
```
