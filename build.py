import json
import re
import shutil
from collections import Counter
from itertools import product
from math import log
from pathlib import Path
from string import ascii_lowercase

from fontTools.colorLib.builder import buildCOLR, buildCPAL
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.otlLib.builder import buildCoverage, buildLookup
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont
from fontTools.ttLib.tables import otTables as ot

from typography import design, restore_layout
from positioning import compile_score

source = Path("source")
out = Path("dist")
out.mkdir(exist_ok=True)

# Distinct cmap glyphs that should match ASCII space or hyphen in calt.
# HarfBuzz already maps missing default-ignorables onto a skipped space glyph,
# and U+3000 onto a real space, so those do not need class folding.
SPACE_CODEPOINTS = (
    0x20,
    0xA0,
    *range(0x2000, 0x200B),
    0x202F,
    0x205F,
)
HYPHEN_CODEPOINTS = (0x2D, 0x2010, 0x2011)


def glyphs_for(cmap, codepoints):
    return sorted({cmap[cp] for cp in codepoints if cp in cmap})


def learned_pairs():
    # Two categorical features, with add-one smoothing and equal class priors.
    for block in (source / "training.txt").read_text().strip().split("\n\n"):
        labels, left, right = zip(*(line.split() for line in block.splitlines()))

        def weights(values, labels=labels):
            counts = Counter(zip(labels, values))
            size = len(set(values))

            def probability(label, token):
                return (counts[label, token] + 1) / (labels.count(label) + size)

            return {v: log(probability("+", v) / probability("-", v)) for v in values}

        for (a, x), (b, y) in product(weights(left).items(), weights(right).items()):
            if x + y >= 1.1:
                yield a + " " + b


def phrases():
    yield from (source / "mined.txt").read_text().splitlines()
    yield from (source / "cues.txt").read_text().splitlines()
    for line in (source / "phrases.txt").read_text().splitlines():
        parts = re.split(r"[{}]", line)
        for combination in product(*(p.split("|") for p in parts)):
            yield "".join(combination)


def set_names(font):
    names = font["name"]
    names.names = [n for n in names.names if n.nameID in (0, 13, 14)]
    for i, value in {
        1: "Slop Sans",
        2: "Regular",
        3: "Slop Sans Regular 3.100",
        4: "Slop Sans Regular",
        5: "Version 3.100",
        6: "SlopSans-Regular",
        10: "Passage scorer distilled from DualDet-v3-9B by EcoGPT https://ecogpt.com https://huggingface.co/ecogpt/dualdet-v3-9b",
    }.items():
        names.setName(value, i, 3, 1, 0x409)


def underlines(font, glyphs):
    glyf = font["glyf"]
    # Use foreground layers for both states so Chrome rasterizes them at the same weight.
    layers = {
        g: [(g, 0xFFFF)]
        for g in set(font.getBestCmap().values())
        if glyf[g].numberOfContours
    }
    for name in sorted(glyphs):
        width, bearing = font["hmtx"][name]
        pen = TTGlyphPen(None)
        # Complete cycles meet at the same height and slope across glyph boundaries.
        cycles = max(1, round(width / 590))
        quarter = width / (cycles * 4)
        amplitude = round(quarter * 0.45)
        pen.moveTo((0, -552))
        for start, direction, center in [(0, 1, -552), (width, -1, -459)]:
            if direction < 0:
                pen.lineTo((width, center))
            for i in range(2 * cycles):
                x = start + direction * 2 * i * quarter
                y = center + direction * (-1) ** i * amplitude
                pen.qCurveTo(
                    (round(x + direction * quarter), center + 2 * (y - center)),
                    (round(x + direction * 2 * quarter), center),
                )
        pen.closePath()
        rule = name + ".line"
        flag = name + ".flag"
        glyf[rule] = pen.glyph()
        font["hmtx"][rule] = width, 0
        pen = TTGlyphPen(glyf)
        layers[flag] = []
        if name != "space":
            pen.addComponent(name, (1, 0, 0, 1, 0, 0))
            layers[flag].append((name, 0xFFFF))
        pen.addComponent(rule, (1, 0, 0, 1, 0, 0))
        glyf[flag] = pen.glyph()
        font["hmtx"][flag] = width, min(0, bearing)
        layers[flag].append((rule, 0))
    font["COLR"] = buildCOLR(layers, version=0)
    font["CPAL"] = buildCPAL([[(0.98, 0.17, 0.25, 1.0)]])


def record(index):
    action = ot.SubstLookupRecord()
    action.SequenceIndex = index
    action.LookupListIndex = 0
    return action


def rule(seq, before=False, after=False):
    r = ot.ChainSubClassRule()
    r.Backtrack = [1] if before else []
    r.Input = seq[1:]
    r.LookAhead = [1] if after else []
    r.SubstLookupRecord = (
        [] if before or after else [record(i) for i in range(len(seq))]
    )
    return r


def dictionary(font, groups, words, letters):
    # Format 2 shares case classes. Word-boundary exceptions run before each match.
    codes = {c: i + 1 for i, c in enumerate(groups)}
    inputs = ot.ClassDef()
    inputs.classDefs = {g: codes[c] for c, names in groups.items() for g in names}
    boundary = ot.ClassDef()
    boundary.classDefs = {g: 1 for g in letters}

    def table(batch):
        t = ot.ChainContextSubst()
        t.Format = 2
        t.InputClassDef = inputs
        t.BacktrackClassDef = t.LookAheadClassDef = boundary
        t.Coverage = buildCoverage(
            [g for c in {w[0] for w in batch} for g in groups[c]],
            font.getReverseGlyphMap(),
        )
        t.ChainSubClassSet = [None] * (len(groups) + 1)
        for word in batch:
            seq = [codes[c] for c in word]
            if not t.ChainSubClassSet[seq[0]]:
                group = ot.ChainSubClassSet()
                group.ChainSubClassRule = [rule(seq[:1], before=True)]
                t.ChainSubClassSet[seq[0]] = group
            rules = t.ChainSubClassSet[seq[0]].ChainSubClassRule
            rules.extend([rule(seq, after=True), rule(seq)])
        return t

    ordered = sorted(words, key=lambda w: (w[0], -len(w), w))
    return buildLookup(
        [table(ordered[i : i + 95]) for i in range(0, len(ordered), 95)],
        table="GSUB",
        extension=True,
    )


CUES = [
    "here's the thing",
    "the best part?",
    "the best part",
    "read that again",
    "buckle up",
    "let's dive in",
    "the good news",
    "the bad news",
    "let that sink in",
    "here's the catch",
    "the bottom line",
    "the key takeaway",
    "the takeaway",
    "think again",
    "picture this",
    "imagine this",
    "full stop",
]


def features(groups, letters):
    names = sorted(set().union(*groups.values()))

    def fmt(chars):
        return " ".join("@c" + str(list(groups).index(c)) for c in chars)

    yield "languagesystem DFLT dflt; languagesystem latn dflt;"
    yield "feature ss01 { pos space 1; } ss01;"
    yield "feature ss02 { pos space 2; } ss02;"
    yield "feature ss03 { pos space 3; } ss03;"
    for i, group in enumerate(groups.values()):
        yield f"@c{i} = [{' '.join(group)}];"
    yield "@word = [" + " ".join(sorted(letters)) + "];"
    yield (
        "@gap = [@word "
        + " ".join(groups[" "])
        + " "
        + " ".join(groups["-"])
        + " quotesingle quoteright];"
    )
    yield (
        "lookup Paint { sub ["
        + " ".join(names)
        + "] by ["
        + " ".join(n + ".flag" for n in names)
        + "]; } Paint;"
    )
    yield "feature calt { lookup Contrast useExtension {"
    yield "ignore sub @word @word';"

    def guard(phrase, suffix):
        first, rest = fmt(phrase).split(" ", 1)
        return f"ignore sub {first}' {rest} {suffix};"

    for cue in CUES:
        if cue[-1].isalpha():
            yield guard(cue, fmt(" ") + " @word")

    def mark(pattern):
        tokens = pattern.split()
        yield "ignore sub " + " ".join(t + "'" for t in tokens) + " @word;"
        yield "sub " + " ".join(t + "' lookup Paint" for t in tokens) + ";"

    for cue in CUES:
        yield from mark(fmt(cue))
    for prefix, suffix in [
        ("it's", "it's"),
        ("it is", "it is"),
        ("is", "it is"),
        ("it's", "it is"),
        ("it is", "it's"),
        ("is", "it's"),
    ]:
        for sep in [", ", ". ", " — "]:
            for length in range(1, 33):
                yield from mark(
                    fmt(prefix + " not just ")
                    + " "
                    + "@gap " * length
                    + fmt(sep + suffix)
                )
    for prefix, suffix in [
        ("you don't need more ", ", you need"),
        ("that's where ", " comes into play"),
        ("this is where ", " comes into play"),
        ("where ", " comes into play"),
        ("stop ", ", start"),
        ("stop ", " and start"),
        ("it's not about ", ", it's about"),
        ("it's not about ", ". it's about"),
        ("this isn't ", ", it's"),
        ("it's not ", ", it's"),
        ("it's not ", ". it's"),
    ]:
        for length in range(2, 29):
            yield from mark(fmt(prefix) + " " + "@gap " * length + fmt(suffix))
    yield "} Contrast; } calt;"
    yield "@run = [" + " ".join(names) + "];"
    yield "feature calt { lookup KeepContext { sub @run @run' by @run; } KeepContext; } calt;"


def main():
    font = TTFont(source / "inter-regular.ttf", recalcTimestamp=False)
    design(font)
    original, gdef = font["GPOS"], font["GDEF"]
    for tag in ("GSUB", "GPOS", "STAT"):
        del font[tag]
    set_names(font)
    cmap = font.getBestCmap()
    groups = {
        c: sorted({cmap[ord(v)] for v in variants})
        for c, variants in [(c, c + c.upper()) for c in ascii_lowercase]
        + [(c, c) for c in " ,.-?!—:0123456789"]
        + [("'", "'’")]
    }
    groups[" "] = glyphs_for(cmap, SPACE_CODEPOINTS)
    groups["-"] = glyphs_for(cmap, HYPHEN_CODEPOINTS)
    letters = {g for c in ascii_lowercase for g in groups[c]}
    underlines(font, set().union(*groups.values()))
    font.getReverseGlyphMap(rebuild=True)
    addOpenTypeFeaturesFromString(font, "\n".join(features(groups, letters)))
    gsub = font["GSUB"].table
    learned = set(learned_pairs())
    words = (set(phrases()) | learned) - set(CUES)
    print(len(words), "phrases including", len(learned), "scored pairs")
    lookups = gsub.LookupList.Lookup
    assert lookups[0].LookupType == 1
    gsub.FeatureList.FeatureRecord[0].Feature.LookupListIndex.insert(1, len(lookups))
    lookups.append(
        dictionary(font, groups, words, letters | {g + ".flag" for g in letters})
    )
    model = json.loads((source / "model.json").read_text())
    rank = json.loads((source / "rank.json").read_text())
    previous = json.loads((source.parent / "training/v2.json").read_text())
    font["GDEF"] = gdef
    restore_layout(font, original)
    compile_score(font, model["weights"], "ss01")
    compile_score(font, previous["weights"], "ss02")
    compile_score(font, rank["weights"], "ss03")
    font["head"].fontRevision = 3.10
    demo = out / "index.html"
    html = demo.read_text()
    for key, params in [("font", model), ("conservative", previous), ("rank", rank)]:
        html = re.sub(
            rf"{key}Cutoff = -?\d+", f"{key}Cutoff = {params['threshold']}", html
        )
    demo.write_text(html)
    font.save(out / "SlopSans.ttf")
    font.flavor = "woff2"
    font.save(out / "SlopSans.woff2")
    shutil.copy(source / "Inter-OFL.txt", out / "OFL.txt")


if __name__ == "__main__":
    main()
