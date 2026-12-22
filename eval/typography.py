"""Shape actual tagged glyphs, then proof the same font in a browser."""

import sys
from io import BytesIO
from pathlib import Path

import uharfbuzz as hb
from fontTools.ttLib import TTFont
from playwright.sync_api import sync_playwright

path = Path(sys.argv[1] if len(sys.argv) > 1 else "dist/SlopSans.ttf").resolve()
tt = TTFont(path)
if tt.flavor:
    # This HarfBuzz build accepts sfnt data. Chrome reads the compressed file directly.
    tt.flavor = None
    sfnt = BytesIO()
    tt.save(sfnt)
    font = hb.Font(hb.Face(sfnt.getvalue()))
else:
    font = hb.Font(hb.Face(path.read_bytes()))
assert font.face.glyph_count == len(tt.getGlyphOrder())


def shape(text, **features):
    buf = hb.Buffer()
    buf.add_str(text)
    buf.guess_segment_properties()
    hb.shape(font, buf, features)
    return [
        (tt.getGlyphName(i.codepoint), p.x_advance, p.x_offset, p.y_offset)
        for i, p in zip(buf.glyph_infos, buf.glyph_positions)
    ]


def advance(text, **features):
    return sum(row[1] for row in shape(text, **features))


pairs = [
    "AV",
    "VA",
    "WA",
    "LT",
    "To",
    "Ta",
    "Yo",
    "Te",
    "Ty",
    "Vi",
    "Wa",
    "Wo",
    "Fo",
    "Pa",
]
delta = {p: advance(p) - advance(p, kern=False) for p in pairs}
print("Signed kerning in font units", delta, flush=True)
specimen = """<style>
@font-face{font-family:Proof;src:url('FONT')}
body{font:17px/1.55 Proof; font-kerning:normal; color:#18191a; padding:36px; margin:0 auto; width:690px}
div{font-size:42px;line-height:1.28}
p{margin:22px 0}
</style>
<div>SALTY AVENUE &nbsp; We’re on our way.<br>
Il1 | Illinois · fjord · Wall St. 014579<br>
“Tea for two?” Voilà, a quiet café.</div>
<p>On Friday, I found a roll of film tucked into my father’s old wallet.
We walked over to the little shop on York Avenue. They still develop prints
on Wednesdays, even though the place has changed hands twice.</p>
<p>Here’s the thing. We thought it was empty. I wanted to take a moment to
write down what we saw in those pictures. Let that sink in.</p>
<p style="font-size:14px">Year 2026 / Qty. 24 · 11:14 AM · 1,045.79 · fj fi ff fl · office · waterfall · Tyrol · Bogotá · Gdańsk</p>
<div>Hamburgefontsiv 4321 &amp; 0O</div>"""
out = Path(".cache/typography")
out.mkdir(parents=True, exist_ok=True)
with sync_playwright() as pw:
    browser = pw.chromium.launch(channel="chrome")
    page = browser.new_page(
        viewport={"width": 770, "height": 580}, device_scale_factor=1
    )
    page.goto(
        path.with_name("index.html").as_uri()
        if path.with_name("index.html").exists()
        else path.parent.as_uri() + "/"
    )
    page.set_content(specimen.replace("FONT", path.as_uri()))
    page.evaluate("document.fonts.ready")
    assert page.evaluate("document.fonts.check('17px Proof')")
    page.screenshot(path=out / (path.stem + "-proof.png"), full_page=True)
    browser.close()
assert all(n < 0 for n in delta.values()), delta
assert len({advance(s) for s in "Il1"}) == 3
printable = bytes(range(32, 256)).decode("cp1252", "ignore").replace(chr(127), "")
assert all(g != ".notdef" for g, *_ in shape(printable))
assert shape("a\u0301") == shape("á")
assert shape("x\u0301")[-1][1:3] != (0, 0)
for line in (
    Path("eval/contract.txt").read_text().splitlines()
    + Path("eval/context.txt").read_text().splitlines()
):
    if "[" not in line:
        continue
    s = line.replace("[", "").replace("]", "")
    marked = shape(s, calt=True)
    assert any(row[0].endswith(".flag") for row in marked), s
    assert [(g.removesuffix(".flag"), *pos) for g, *pos in marked] == shape(
        s, calt=False
    ), s
for tag in ("ss01", "ss02", "ss03"):
    text = " You can work with us on Friday. "
    assert advance(text, **{tag: True}) - advance(text) == advance(
        text, kern=False, **{tag: True}
    ) - advance(text, kern=False)
