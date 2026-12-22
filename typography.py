"""Keep the text face and its decorated glyphs metrically interchangeable."""

from copy import copy
from unicodedata import normalize

from fontTools.otlLib.builder import buildLookup, buildPairPosGlyphs, buildValue
from fontTools.pens.recordingPen import RecordingPen, replayRecording
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.ttGlyphPen import TTGlyphPen


def design(font):
    # Use companion glyphs together with their original kerning and mark anchors.
    suffixes = {
        "I": ".1",
        "G": ".1",
        "l": ".ss02",
        "i": ".ss07",
        "j": ".ss07",
        "4": ".ss01",
    }
    for table in font["cmap"].tables:
        if not table.isUnicode():
            continue
        for code, name in table.cmap.items():
            suffix = suffixes.get(normalize("NFD", chr(code))[0])
            if suffix and name + suffix in font["glyf"]:
                table.cmap[code] = name + suffix

    refine_letters(font)
    # Soften the square dot shared by the companion i and j. Keep its anchor.
    soft_dot(font, "uni0307.ss07", 214, 60, 8)
    soft_dot(font, "period", 248, 80, 11)
    # These marks have a separate dot contour. Match the period's curvature,
    # retaining their original bounding boxes and side bearings.
    for name in ("exclam", "question", "exclamdown", "questiondown"):
        glyph = font["glyf"][name]
        start = glyph.endPtsOfContours[0] + 1
        dot = glyph.coordinates[start:]
        x = min(a for a, b in dot)
        y = min(b for a, b in dot)
        strokes, _ = split_outline(font["glyf"], name)
        pen = TTGlyphPen(None)
        replayRecording(strokes, pen)
        draw_dot(pen, x, y, 269, 90)
        font["glyf"][name] = pen.glyph()
    # Comma and semicolon also use the right quotation mark in this face.
    pen = TTGlyphPen(None)
    pen.moveTo((160, 923))
    pen.lineTo((230, 1412))
    pen.qCurveTo((240, 1490), (300, 1490))
    pen.lineTo((405, 1490))
    pen.qCurveTo((470, 1490), (450, 1420))
    pen.lineTo((298, 923))
    pen.closePath()
    font["glyf"]["quoteright"] = pen.glyph()
    left = TTGlyphPen(None)
    rotated = TransformPen(left, (-1, 0, 0, -1, 614, 2413))
    font["glyf"]["quoteright"].draw(rotated, font["glyf"])
    font["glyf"]["quoteleft"] = left.glyph()
    font["hmtx"]["quoteleft"] = (534, 144)


def soft_dot(font, name, w, r, dy):
    glyph = font["glyf"][name]
    x, y = (glyph.xMin + glyph.xMax - w) // 2, glyph.yMin + dy
    pen = TTGlyphPen(None)
    draw_dot(pen, x, y, w, r)
    font["glyf"][name] = pen.glyph()
    font["hmtx"][name] = (font["hmtx"][name][0], x)


def draw_dot(pen, x, y, w, r):
    pen.moveTo((x + r, y))
    pen.qCurveTo((x, y), (x, y + r))
    pen.lineTo((x, y + w - r))
    pen.qCurveTo((x, y + w), (x + r, y + w))
    pen.lineTo((x + w - r, y + w))
    pen.qCurveTo((x + w, y + w), (x + w, y + w - r))
    pen.lineTo((x + w, y + r))
    pen.qCurveTo((x + w, y), (x + w - r, y))
    pen.closePath()


def alias_rows(coverage, rows, aliases):
    # All flag glyphs follow the original glyphs, sorted by their names.
    reverse = {aliases[n]: i for i, n in enumerate(coverage.glyphs) if n in aliases}
    for alias in sorted(reverse):
        coverage.glyphs.append(alias)
        if rows is not None:
            rows.append(rows[reverse[alias]])


def restore_layout(font, original):
    aliases = {
        name: name + ".flag"
        for name in font.getGlyphOrder()
        if name + ".flag" in font["glyf"]
    }
    classes = font["GDEF"].table.GlyphClassDef.classDefs
    for name, alias in aliases.items():
        if name in classes:
            classes[alias] = classes[name]
    gpos = original.table
    order = font.getReverseGlyphMap()
    for lookup in gpos.LookupList.Lookup:
        for sub in lookup.SubTable:
            table = getattr(sub, "ExtSubTable", sub)
            if hasattr(table, "BaseCoverage"):
                alias_rows(table.BaseCoverage, table.BaseArray.BaseRecord, aliases)
            if hasattr(table, "PairSet"):
                for pair_set in table.PairSet:
                    for record in pair_set.PairValueRecord.copy():
                        if record.SecondGlyph in aliases:
                            duplicate = copy(record)
                            duplicate.SecondGlyph = aliases[record.SecondGlyph]
                            pair_set.PairValueRecord.append(duplicate)
                    pair_set.PairValueRecord.sort(key=lambda r: order[r.SecondGlyph])
                alias_rows(table.Coverage, table.PairSet, aliases)
            elif hasattr(table, "ClassDef1"):
                alias_rows(table.Coverage, None, aliases)
                for classes in (table.ClassDef1.classDefs, table.ClassDef2.classDefs):
                    classes.update(
                        {a: classes[n] for n, a in aliases.items() if n in classes}
                    )

    pairs = {}
    for pair, value in {"Pa": -45, "Vi": -16}.items():
        left, right = [font.getBestCmap()[ord(c)] for c in pair]
        for l in (left, aliases[left]):
            for r in (right, aliases[right]):
                pairs[l, r] = (buildValue({"XAdvance": value}), None)
    lookups = gpos.LookupList.Lookup
    for record in gpos.FeatureList.FeatureRecord:
        if record.FeatureTag == "kern":
            record.Feature.LookupListIndex.append(len(lookups))
    lookups.append(buildLookup(buildPairPosGlyphs(pairs, order), table="GPOS"))
    features = gpos.FeatureList.FeatureRecord
    first = len(features)
    features.extend(font["GPOS"].table.FeatureList.FeatureRecord)
    for record in gpos.ScriptList.ScriptRecord:
        script = record.Script
        for lang in [script.DefaultLangSys, *(r.LangSys for r in script.LangSysRecord)]:
            if lang:
                lang.FeatureIndex.extend(range(first, len(features)))
    font["GPOS"] = original


def refine_letters(font):
    # The source outlines are pinned. Edit base letters so their accented
    # composites inherit the same terminals without moving the anchors.
    glyf = font["glyf"]
    # Open up the apertures and use a consistent angled cut on the terminals.
    changes = {
        "a": {21: (335, 866), 22: (306, 836), 23: (149, 918), 24: (217, 1018)},
        "e": {
            33: (800, 168),
            34: (869, 226),
            35: (895, 274),
            36: (1053, 201),
            37: (1004, 109),
        },
        "c": {
            12: (1014, 944),
            13: (1043, 880),
            14: (878, 805),
            15: (861, 841),
            31: (864, 261),
            32: (881, 312),
            33: (1047, 237),
            34: (1017, 166),
        },
        "t": {
            0: (576, 1118),
            1: (545, 964),
            4: (188, 1346),
            5: (368, 1412),
            11: (549, 156),
            12: (594, 171),
            13: (643, 29),
            14: (597, 8),
        },
        "l.ss02": {11: (472, 155), 12: (505, 169), 13: (555, 23), 14: (511, 4)},
        "f": {0: (636, 1118), 1: (605, 964)},
        "r": {10: (725, 1131), 11: (699, 950), 12: (680, 955)},
        "y": {0: (116, -389), 1: (174, -236), 2: (207, -252), 26: (166, -413)},
    }
    for name, edits in changes.items():
        for point, position in edits.items():
            glyf[name].coordinates[point] = position

    # Lighten the I crossbars and soften their joins with the stem.
    pen = TTGlyphPen(None)
    pen.moveTo((92, 0))
    pen.lineTo((92, 148))
    pen.lineTo((278, 148))
    pen.qCurveTo((357, 148), (357, 215))
    pen.lineTo((357, 1275))
    pen.qCurveTo((357, 1342), (278, 1342))
    pen.lineTo((92, 1342))
    pen.lineTo((92, 1490))
    pen.lineTo((811, 1490))
    pen.lineTo((811, 1342))
    pen.lineTo((626, 1342))
    pen.qCurveTo((547, 1342), (547, 1275))
    pen.lineTo((547, 215))
    pen.qCurveTo((547, 148), (626, 148))
    pen.lineTo((811, 148))
    pen.lineTo((811, 0))
    pen.closePath()
    glyf["I.1"] = pen.glyph()

    # Carry the Q's diagonal into a curved tail, keeping the original bowl.
    _, bowl = split_outline(glyf, "Q")
    pen = TTGlyphPen(None)
    pen.moveTo((717, 447))
    pen.lineTo((922, 447))
    pen.lineTo((1082, 251))
    pen.qCurveTo((1229, 48), (1414, 42))
    pen.lineTo((1445, -130))
    pen.qCurveTo((1181, -138), (970, 132))
    pen.closePath()
    replayRecording(bowl, pen)
    glyf["Q"] = pen.glyph()


def split_outline(glyf, name):
    outline = RecordingPen()
    glyf[name].draw(outline, glyf)
    end = outline.value.index(("closePath", ())) + 1
    return outline.value[:end], outline.value[end:]
