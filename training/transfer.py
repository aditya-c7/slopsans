"""Prepare held-out COAI and MAGE pairs in stable order."""

import csv
import json
from pathlib import Path

import duckdb
from corpus import normalize
from huggingface_hub import hf_hub_download


def sample():
    science = hf_hub_download(
        "coai/ai-text-detection-benchmark",
        "data/test-00000-of-00001.parquet",
        repo_type="dataset",
        revision="54f5d8332726cb9188fd6c3b5699ac350e62e282",
    )
    mage = hf_hub_download(
        "yaful/MAGE",
        "test_ood_set_gpt.csv",
        repo_type="dataset",
        revision="342663f0a2b775455c023f5d36a1341ff0ec5402",
    )

    def shorten(s):
        return " ".join(normalize(s).split()[:160])

    groups = {}
    for text, label in duckdb.sql(
        f"select text,label_text from '{science}' order by text"
    ).fetchall():
        groups.setdefault("science", [[], []])[int(label == "ai")].append(shorten(text))
    with open(mage, encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            if len(row["text"].split()) < 45:
                continue
            groups.setdefault(row["src"].split("_")[0], [[], []])[
                1 - int(row["label"])
            ].append(shorten(row["text"]))
    return {k: list(zip(*v)) for k, v in groups.items()}


if __name__ == "__main__":
    groups = sample()
    Path(".cache/groups.json").write_text(
        json.dumps({k: len(v) for k, v in groups.items()})
    )
    Path(".cache/slop-transfer.json").write_text(
        json.dumps([pair for v in groups.values() for pair in v])
    )
