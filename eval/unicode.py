"""Check calt matching across Unicode spaces, hyphens, and ignorables."""

import sys
from io import BytesIO
from pathlib import Path

import uharfbuzz as hb
from fontTools.ttLib import TTFont
from PIL import Image
from playwright.sync_api import sync_playwright

root = Path(__file__).resolve().parents[1]
path = Path(sys.argv[1]) if len(sys.argv) > 1 else root / "dist/SlopSans.ttf"
tt = TTFont(path)
if tt.flavor:
    tt.flavor = None
    packed = BytesIO()
    tt.save(packed)
    face = hb.Face(packed.getvalue())
else:
    face = hb.Face(path.read_bytes())
font = hb.Font(face)


def flagged(text):
    buf = hb.Buffer()
    buf.add_str(text)
    buf.guess_segment_properties()
    hb.shape(font, buf, {"calt": True, "kern": False, "liga": False})
    return any(tt.getGlyphName(g.codepoint).endswith(".flag") for g in buf.glyph_infos)


CASES = [
    ("Let that sink in", True),
    ("Let that sink\u00a0in", True),
    ("Let\u00a0that\u00a0sink\u00a0in", True),
    ("Let that sink\u2009in", True),
    ("Let that sink\u202fin", True),
    ("Let that sink\u2007in", True),
    ("Let that sink\u3000in", True),
    ("delve into the intricacies of innovation", True),
    ("delve\u00a0into the intricacies of innovation", True),
    ("This will be a game-changer.", True),
    ("This will be a game\u2011changer.", True),
    ("This will be a game\u2010changer.", True),
    ("Let that si\u00adnk in", True),
    ("Let that sink \u200bin", True),
    ("Let that sink\u200bin", False),
    ("Let that sink inside.", False),
    ("I need to unlock the front door.", False),
]


def main():
    misses = []
    for text, expect in CASES:
        got = flagged(text)
        print(("FLAG" if got else "MISS"), "want", "FLAG" if expect else "MISS", repr(text))
        if got != expect:
            misses.append((text, expect, got))
    woff = root / "dist/SlopSans.woff2"
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome")
        page = browser.new_page(
            viewport={"width": 1120, "height": 820}, device_scale_factor=2
        )
        page.goto((root / "eval/fixture.html").as_uri())
        page.evaluate(
            """async url=>{
            const font=await new FontFace('Test', 'url("'+url+'")').load()
            document.fonts.add(font)
        }""",
            woff.resolve().as_uri(),
        )
        field = page.locator("div")

        def red():
            im = Image.open(BytesIO(field.screenshot())).convert("RGB")
            return sum(
                r > 170 and g < 110 and b < 130 for r, g, b in im.get_flattened_data()
            )

        for text, expect in [
            ("Let that sink in", True),
            ("Let that sink\u00a0in", True),
            ("Let that sink\u2009in", True),
            ("This will be a game\u2011changer.", True),
            ("Let that sink inside.", False),
        ]:
            field.fill(text)
            count = red()
            painted = count > 500
            print("chrome", repr(text), "red", count, "painted", painted)
            if painted != expect:
                misses.append((text, expect, painted))
        browser.close()
    if misses:
        print("unicode misses", misses)
        sys.exit(1)


if __name__ == "__main__":
    main()
