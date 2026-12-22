"""Rank recurring AI phrases against matched human text, excluding validation and test."""

import math
import re
from collections import Counter
from pathlib import Path

from corpus import hape, mage, pairs


def grams(s):
    words = re.findall("[a-z]+(?:[-'][a-z]+)*|[^a-z ]", s.lower())
    return {
        " ".join(words[i : i + n])
        for n in range(2, 6)
        for i in range(len(words) - n + 1)
        if words[i][0].isalpha()
    }


def main():
    data = (
        pairs()[1000:]
        + mage("train")
        + [pair for group in list(hape())[800:] for pair in group]
    )
    # Prune rare phrases after the first pass before counting negatives.
    counts = Counter()
    for _, t in data:
        counts.update(grams(t))
    popular = {
        s: n
        for s, n in counts.items()
        if n >= 12 and len(s) >= 9 and re.fullmatch("[a-z '-]+", s)
    }
    del counts
    human = Counter()
    for s, _ in data:
        human.update(grams(s).intersection(popular))
    ranked = []
    for s, n in popular.items():
        h = human[s]
        ratio = (n + 1) / (h + 1)
        if ratio >= 6:
            ranked.append((math.log(ratio) * math.log(n), n, h, s))
    Path(".cache/ranked-cues.tsv").write_text(
        "".join(f"{n}\t{h}\t{s}\n" for _, n, h, s in sorted(ranked, reverse=True))
    )


def export():
    # Require both distributional evidence and a rhetorical cue. Rare nouns
    # such as medical terminology are often corpus-specific topic indicators.
    cue = re.compile(
        r"\b(?:delv\w+|tapestry of|multifaceted|seamless\w*|pivotal|vibrant|intricate|palpable|transformative|ever-evolving|unwavering|innovation|profound|revolutioniz\w+|poignant|indelible|unparalleled|testament to|holistic|comprehensive|robust|dynamic|foster\w*|empower\w*|leverag\w+|harness\w*|unlock\w+|navigate the|navigating the|shaping the|kaleidoscope|interplay|interconnected|underscor\w+|the complexities|cutting-edge|a myriad of|sense of purpose|the importance of|a wide range of|a variety of factors|further research is needed|as an ai|helpful assistant|i hope this helps|i hope that helps|i can assist you|is there anything else|it's (?:also )?(?:important|crucial|essential) to|it is (?:also )?(?:important|crucial|essential) to|it's always a good idea|there are several reasons why|it's worth noting|in conclusion|in summary|in today's|there are a few reasons|it's not just about|in the world of|couldn't help but feel|couldn't shake the feeling|felt a sense of|as we navigate|the intricate|a powerful reminder|a stark reminder|let's dive|let's explore)\b"
    )
    selected = set()
    for line in Path(".cache/ranked-cues.tsv").read_text().splitlines():
        n, h, s = line.split("\t")
        if int(n) < 16 or int(n) < 10 * (int(h) + 1) or not cue.match(s):
            continue
        if s.endswith(
            (
                " the",
                " a",
                " an",
                " and",
                " or",
                " that the",
                " your",
                " my",
                " this",
                " their",
            )
        ):
            continue
        if s in {
            "revolutionize the way we",
            "let's dive",
            "let's dive deeper",
            "the intricate",
            "vibrant colors",
            "vibrant colors of",
            "felt a sense of relief",
            "the complexities",
            "it is important",
            "it's important",
            "pivotal for",
            "pivotal in",
            "palpable in",
            "palpable as",
        }:
            continue
        if s.startswith(("a tapestry of", "tapestry of", "delve into", "delving into")):
            continue
        if len(s.split()) >= 2 and len(s) < 60:
            selected.add(s)
    Path("source/mined.txt").write_text("\n".join(sorted(selected)) + "\n")


if __name__ == "__main__":
    main()
    export()
