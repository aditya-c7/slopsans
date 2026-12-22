"""Shape actual font binaries. Brackets define exact expected spans."""

import hashlib
import json
import re
import sys
import time
from pathlib import Path

import uharfbuzz as hb
from fontTools.ttLib import TTFont

root = Path(__file__).resolve().parents[1]
here = root / "eval"
path = Path(sys.argv[1]) if len(sys.argv) > 1 else root / "dist/SlopSans.ttf"
tt = TTFont(path)
face = hb.Face(path.read_bytes())
font = hb.Font(face)


def shape(text, enabled):
    buf = hb.Buffer()
    buf.add_str(text)
    buf.guess_segment_properties()
    hb.shape(font, buf, {"calt": enabled, "kern": False, "liga": False})
    return [
        (g.cluster, tt.getGlyphName(g.codepoint), p.x_advance)
        for g, p in zip(buf.glyph_infos, buf.glyph_positions)
    ]


def inspect(text):
    actual = shape(text, True)
    control = shape(text, False)
    assert len(actual) == len(control) == len(text), (text, actual)
    assert [(i, n.removesuffix(".flag"), w) for i, n, w in actual] == control, text
    return {i for i, n, w in actual if n.endswith(".flag")}


def display(text, indices):
    return "".join(
        ("[" if i in indices and i - 1 not in indices else "")
        + c
        + ("]" if i in indices and i + 1 not in indices else "")
        for i, c in enumerate(text)
    )


contract = []
for line in (here / "contract.txt").read_text().splitlines() + (
    here / "context.txt"
).read_text().splitlines():
    text = line.replace("[", "").replace("]", "")
    expected = {
        i
        for j, m in enumerate(re.finditer(r"\[(.*?)\]", line))
        for i in range(m.start() - 2 * j, m.end() - 2 * j - 2)
    }
    actual = inspect(text)
    if actual != expected:
        contract.append([line, display(text, actual)])
print("Exact misses", len(contract), *contract[:10], sep="\n")
report = {"sha256": hashlib.sha256(path.read_bytes()).hexdigest(), "misses": contract}
dataset = next(
    (
        d
        for d in ["blind", "validation", "final", "release", "unseen", "extra"]
        if "--" + d in sys.argv
    ),
    None,
)
if dataset:
    rows = json.loads((here / (dataset + ".json")).read_text())
    for row in rows:
        s, t = row["text"], row["target"]
        a = inspect(s)
        start = s.index(t)
        row["rendered"] = display(s, a)
        row["partial"] = bool(a & set(range(start, start + len(t))))
        row["hit"] = bool(t) and set(range(start, start + len(t))) <= a
        row["false_alarm"] = not t and bool(a)
    for genre in sorted({r["genre"] for r in rows}) + ["all"]:
        group = [r for r in rows if genre == "all" or r["genre"] == genre]
        pos = sum(bool(r["target"]) for r in group)
        hits = sum(r["hit"] for r in group)
        fp = sum(r["false_alarm"] for r in group)
        print(
            genre,
            "fully covered",
            hits,
            "/",
            pos,
            "overlap",
            sum(r["partial"] for r in group),
            "false alarms",
            fp,
            "/",
            len(group) - pos,
        )
    report[dataset] = rows
    report["meets_goal"] = hits / pos >= 0.75 and fp / (len(group) - pos) <= 0.05
text = " ".join((here / "contract.txt").read_text().splitlines())
start = time.perf_counter()
for _ in range(50):
    shape(text, True)
report["ms_per_pass"] = round((time.perf_counter() - start) * 20, 2)
print(len(text), "characters", report["ms_per_pass"], "ms")
(here / (path.stem + ("-" + dataset if dataset else "") + ".json")).write_text(
    json.dumps(report, indent=2, ensure_ascii=False)
)
sys.exit(bool(contract) or not report.get("meets_goal", True))
