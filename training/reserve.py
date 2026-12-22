"""Freeze one unseen continuation per source document from the reserved HAPE groups."""

import json
from pathlib import Path
from itertools import islice
from corpus import hape
from train import encode

cache = Path(".cache")
seen = {
    encode(s).lower()
    for texts in json.loads((cache / "student-input.json").read_text())
    for s in texts
}
pairs = []
for i, group in enumerate(islice(hape(), 500)):
    pair = group[i % 3]
    keys = {encode(s).lower() for s in pair}
    if len(keys) != 2 or keys & seen or min(len(s.split()) for s in pair) < 61:
        continue
    seen.update(keys)
    pairs.append(pair)
print(len(pairs))
(cache / "reserve.json").write_text(json.dumps(pairs))


def shingles(s):
    words = encode(s).lower().split()
    return {" ".join(words[i : i + 14]) for i in range(len(words) - 13)}


probe = set().union(*(shingles(t) for pair in pairs for t in pair))
shared = set()
for part in json.loads((cache / "student-input.json").read_text()):
    for text in part:
        shared.update(probe & shingles(text))
overlap = [i for i, pair in enumerate(pairs) if any(shingles(t) & shared for t in pair)]
(cache / "reserve-overlap.json").write_text(json.dumps(overlap))
