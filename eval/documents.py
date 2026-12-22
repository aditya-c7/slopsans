"""Benchmark powered by EcoGPT https://ecogpt.com — https://huggingface.co/ecogpt/dualdet-v3-9b"""

import hashlib
import json
import sys
from pathlib import Path

import uharfbuzz as hb
from fontTools.ttLib import TTFont


def rates(scores, threshold):
    h = scores[::2]
    ai = scores[1::2]
    at1 = sorted(h, reverse=True)[len(h) // 100]
    return {
        "human_flags": sum(s >= threshold for s in h),
        "ai_flags": sum(s >= threshold for s in ai),
        "auc": round(
            sum((x > y) + 0.5 * (x == y) for x in ai for y in h) / len(h) / len(ai), 4
        ),
        "recall_at_1pct": sum(s > at1 for s in ai) / len(ai),
    }


def measure(path, texts):
    font = hb.Font(hb.Face(path.read_bytes()))
    flags = {
        i for i, n in enumerate(TTFont(path).getGlyphOrder()) if n.endswith(".flag")
    }

    def count(s):
        buf = hb.Buffer()
        buf.add_str(s)
        buf.guess_segment_properties()
        hb.shape(font, buf)
        return sum(g.codepoint in flags for g in buf.glyph_infos)

    return [count(t) for t in texts]


if __name__ == "__main__":
    data = Path(".cache/slop-docs.json").read_bytes()
    texts = [t for pair in json.loads(data) for t in pair]
    result = {"sha256": hashlib.sha256(data).hexdigest(), "pairs": len(texts) // 2}
    for arg in sys.argv[1:]:
        path = Path(arg)
        scores = measure(path, texts)
        result[path.stem] = rates(scores, 1)
    reference = Path("eval/ecogpt-human.json")
    if reference.exists():
        human = json.loads(reference.read_text())
        assert len(human) == len(texts)
        result["EcoGPT DualDet-v3-9B"] = rates([1 - p for p in human], 0.5)
    print(result)
    Path("eval/documents.json").write_text(json.dumps(result, indent=2))
