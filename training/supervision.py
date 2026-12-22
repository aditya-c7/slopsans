"""Prepare training inputs without reading any held-out teacher labels."""

import hashlib
import json
import shutil
import random
from pathlib import Path

from train import encode, split


def prepare():
    dev, train = split()
    forbidden = {
        encode(t).lower()
        for suffix in ("docs", "transfer")
        for pair in json.loads(Path(f".cache/slop-{suffix}.json").read_text())
        for t in pair
    }
    samples = []
    for batch in [dev, train]:
        random.Random(703).shuffle(batch)
        texts = []
        for pair in batch:
            if any(encode(t).lower() in forbidden for t in pair):
                continue
            texts.extend(pair)
            forbidden.update(encode(t).lower() for t in pair)
        samples.append(texts)
    print(list(map(len, samples)))
    data = json.dumps(samples).encode()
    if (
        hashlib.sha256(data).hexdigest()
        != "1b2456aab630dd3a8a1698edf8610d71c85cf58112036cd2aa3c40a56dc23635"
    ):
        raise ValueError(
            "Training order changed. Regenerate EcoGPT labels before using new inputs."
        )
    Path(".cache/student-input.json").write_bytes(data)
    shutil.copyfile("training/ecogpt-probabilities.json", ".cache/teacher-human.json")


if __name__ == "__main__":
    prepare()
