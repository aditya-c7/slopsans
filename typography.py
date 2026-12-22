"""Keep the text face and its decorated glyphs metrically interchangeable."""

from copy import copy
from unicodedata import normalize

from fontTools.otlLib.builder import buildLookup, buildPairPosGlyphs, buildValue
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

    # Soften the square dot shared by the companion i and j. Keep its anchor.
    soft_dot(font, "uni0307.ss07", 214, 60, 8)
    soft_dot(font, "period", 248, 80, 11)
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
    pen.moveTo((x + r, y))
    pen.qCurveTo((x, y), (x, y + r))
    pen.lineTo((x, y + w - r))
    pen.qCurveTo((x, y + w), (x + r, y + w))
    pen.lineTo((x + w - r, y + w))
    pen.qCurveTo((x + w, y + w), (x + w, y + w - r))
    pen.lineTo((x + w, y + r))
    pen.qCurveTo((x + w, y), (x + w - r, y))
    pen.closePath()
    font["glyf"][name] = pen.glyph()
    font["hmtx"][name] = (font["hmtx"][name][0], x)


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
