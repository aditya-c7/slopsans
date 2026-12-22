"""Drop whole evaluation pairs if either side repeats a training or calibration passage."""

import json
import re
from pathlib import Path

from train import split


def key(s):
    return re.sub(
        " +", " ", re.sub("[^a-z ,.'?!:;-]+", " ", s.replace(r"\n", " ").lower())
    ).strip()


dev, train = split()
seen = {key(t) for batch in (dev, train) for pair in batch for t in pair}
data = [
    pair
    for name in ("docs", "transfer")
    for pair in json.loads(Path(f".cache/slop-{name}.json").read_text())
]
omit = [i for i, pair in enumerate(data) if any(key(t) in seen for t in pair)]
print("Excluded pair indices", omit)
Path("eval/exclusions.json").write_text(json.dumps(omit))
