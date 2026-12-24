"""Compare first-160 and windowed ss03 decisions on long passages."""

import json
import re
from pathlib import Path

import uharfbuzz as hb

ROOT = Path(__file__).resolve().parents[1]
CUTOFF = json.loads((ROOT / "source/rank.json").read_text())["threshold"]
FONT = hb.Font(hb.Face((ROOT / "dist/SlopSans.ttf").read_bytes()))


def clean(sample):
    sample = " ".join(sample.replace("’", "'").split())
    return (
        " "
        + re.sub(
            " +",
            " ",
            re.sub(
                "[^a-zA-Z0 ,.'?!:;-]+",
                " ",
                re.sub("[0-9]+", "0", sample.replace("\\n", " ")),
            ),
        ).strip()
        + " "
    )


def render(text, active):
    buf = hb.Buffer()
    buf.add_str(text)
    buf.guess_segment_properties()
    hb.shape(FONT, buf, {"calt": False, "ss03": active, "kern": False})
    return sum(g.x_advance for g in buf.glyph_positions)


def score(sample):
    text = clean(sample)
    return render(text, True) - render(text, False)


def windows(text, size=160, stride=80):
    words = text.split()
    if len(words) <= size:
        return [" ".join(words)]
    out = []
    start = 0
    while start < len(words):
        piece = words[start : start + size]
        if len(piece) < 45:
            break
        out.append(" ".join(piece))
        if start + size >= len(words):
            break
        start += stride
    return out


def first160(text):
    return score(" ".join(text.split()[:160]))


def windowed(text):
    return max(score(piece) for piece in windows(text))


def main():
    human = (
        "On Friday I found a roll of film tucked into my father's old wallet. "
        "We walked over to the little shop on York Avenue. They still develop prints "
        "on Wednesdays, even though the place has changed hands twice. "
    ) * 12
    tail = (
        "In today's fast-paced world, it is essential to leverage cutting-edge technology "
        "to unlock the full potential of your business. "
    ) * 8
    mixed = " ".join(human.split()[:160]) + " " + tail
    print("cutoff", CUTOFF)
    print("human first160", first160(human), "windowed", windowed(human))
    print("mixed first160", first160(mixed), "windowed", windowed(mixed))
    print("tail first160", first160(tail), "windowed", windowed(tail))
    assert first160(mixed) < CUTOFF
    assert windowed(mixed) >= CUTOFF
    assert first160(human) < CUTOFF
    docs = ROOT / ".cache/slop-docs.json"
    if docs.exists():
        pairs = json.loads(docs.read_text())
        short_h = short_a = win_h = win_a = 0
        for human_doc, ai_doc in pairs[:200]:
            short_h += first160(human_doc) >= CUTOFF
            short_a += first160(ai_doc) >= CUTOFF
            win_h += windowed(human_doc) >= CUTOFF
            win_a += windowed(ai_doc) >= CUTOFF
        print("hc3 first160 human/ai", short_h, short_a, "windowed", win_h, win_a)
        assert (short_h, short_a) == (win_h, win_a)


if __name__ == "__main__":
    main()
