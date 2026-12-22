"""Compile additive character n-grams to opt-in OpenType advance adjustments."""

from collections import defaultdict

from fontTools.otlLib.builder import (
    buildCoverage,
    buildLookup,
    buildSinglePos,
    buildValue,
)
from fontTools.ttLib.tables import otTables as ot


def compile_score(font, weights, tag):
    glyph_map = font.getReverseGlyphMap()
    chars = sorted(set("".join(weights)))
    glyphs = {c: font.getBestCmap()[ord(c)] for c in chars}
    codes = {c: i + 1 for i, c in enumerate(chars)}
    classes = ot.ClassDef()
    classes.classDefs = {glyphs[c]: codes[c] for c in chars}
    gpos = font["GPOS"].table
    lookups = gpos.LookupList.Lookup
    feature = next(r for r in gpos.FeatureList.FeatureRecord if r.FeatureTag == tag)
    feature.Feature.LookupListIndex = []
    actions = {}
    by_weight = defaultdict(dict)
    for token, value in weights.items():
        by_weight[value][glyphs[token[0]]] = buildValue({"XAdvance": value})
    for weight, values in sorted(by_weight.items()):
        actions[weight] = len(lookups)
        lookups.append(buildLookup(buildSinglePos(values, glyph_map), table="GPOS"))

    def table(batch):
        t = ot.ChainContextPos()
        t.Format = 2
        t.InputClassDef = t.BacktrackClassDef = t.LookAheadClassDef = classes
        t.Coverage = buildCoverage({glyphs[s[0]] for s in batch}, glyph_map)
        t.ChainPosClassSet = [None] * (len(chars) + 1)
        for s in batch:
            first = codes[s[0]]
            if t.ChainPosClassSet[first] is None:
                group = ot.ChainPosClassSet()
                group.ChainPosClassRule = []
                t.ChainPosClassSet[first] = group
            r = ot.ChainPosClassRule()
            # Only consume the first character so adjacent n-grams can overlap.
            r.Input = []
            r.Backtrack = []
            r.LookAhead = [codes[c] for c in s[1:]]
            action = ot.PosLookupRecord()
            action.SequenceIndex = 0
            action.LookupListIndex = actions[weights[s]]
            r.PosLookupRecord = [action]
            t.ChainPosClassSet[first].ChainPosClassRule.append(r)
        return t

    for length in sorted(set(map(len, weights))):
        grams = sorted(s for s in weights if len(s) == length)
        feature.Feature.LookupListIndex.append(len(lookups))
        lookups.append(
            buildLookup(
                [table(grams[i : i + 1800]) for i in range(0, len(grams), 1800)],
                table="GPOS",
                extension=True,
            )
        )
