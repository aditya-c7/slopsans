"""Render the head-to-head report from the measured font output."""

import json
import re
from html import escape
from pathlib import Path

base = Path(__file__).parent


def load(file):
    return json.loads((base / file).read_text())


ranking = load("ranking.json")
old_texts = {
    r["text"].casefold()
    for name in ("blind", "validation", "final", "release")
    for r in load(name + ".json")
}
rows = []
seen = set(old_texts)
for name in ("unseen", "extra"):
    for row in load("SlopSans-" + name + ".json")[name]:
        key = row["text"].casefold()
        if key not in seen:
            seen.add(key)
            rows.append(row)


def chart():
    svg = ["""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 760" role="img" aria-labelledby="title" style="font-family:'Rethink Sans',Arial,sans-serif">
<title id="title">Share of AI passages detected with at most 1% of human passages flagged</title>
<rect width="1200" height="760" fill="white"/>
<g fill="#2563eb">
<g transform="translate(51 40) scale(.054)"><path fill-rule="evenodd" d="M287.56,0H745.26A27.06,27.06,0,0,1,772.32,27.06V484.77A27.06,27.06,0,0,1,745.26,511.83H284.51A24.01,24.01,0,0,1,260.5,487.82V27.06A27.06,27.06,0,0,1,287.56,0ZM260.5,358.28a153.55,153.55,0,1,0,307.1,0a153.55,153.55,0,1,0,-307.1,0Z"/><circle cx="153.55" cy="377.64" r="153.55"/></g>
<text x="103" y="68" font-size="30" font-weight="600" letter-spacing="-1">context.dev</text>
</g>
<text x="1144" y="68" text-anchor="end" font-size="24" fill="#535863">Slop Sans</text>
<text x="52" y="151" font-size="60" letter-spacing="-2">AI passages <tspan fill="#2563eb">caught</tspan></text>
<text x="55" y="202" font-size="27" fill="#535863">Each model could flag at most 1% of human passages.</text>"""]
    for key, y, title in [
        ("all", 286, "Six development sources"),
        ("reserve_clean", 515, "HAPE reserve after overlap filtering"),
    ]:
        n = ranking[key]["ss03"]["pairs"]
        svg.append(f'<text x="55" y="{y}" font-size="30" font-weight="600">{title}</text>')
        svg.append(f'<text x="1144" y="{y}" text-anchor="end" font-size="23" fill="#535863">{n:,} human + {n:,} AI</text>')
        for i, (model, label, color) in enumerate([
            ("ss03", "Slop Sans", "#2563eb"), ("EcoGPT", "EcoGPT", "#65449c")
        ]):
            value = ranking[key][model]["recall"]
            cy = y + 64 + i * 69
            svg.append(f'<text x="55" y="{cy+10}" font-size="28">{label}</text>')
            for j in range(100):
                x = 284 + (j % 50) * 14
                dy = cy - 7 + (j // 50) * 14
                active = j < round(100 * value)
                fill, stroke = (color, color) if active else ("white", "#d6dae3")
                svg.append(f'<circle cx="{x}" cy="{dy}" r="4.6" fill="{fill}" stroke="{stroke}"/>')
            svg.append(f'<text x="1144" y="{cy+13}" text-anchor="end" font-size="39" font-weight="600">{value:.1%}</text>')
    svg.append('<text x="55" y="731" font-size="21" fill="#535863">Dots show rounded percentages. The reserve uses new documents from a familiar corpus.</text></svg>')
    return "\n".join(svg)


(base.parent / "docs/assets/benchmark.svg").write_text(chart() + "\n")
def marked(s):
    return re.sub(r"\[([^\]]+)\]", r"<u>\1</u>", escape(s))


parts = [
    """<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Slop Sans evaluation</title>
<style>
body{font:16px/1.55 system-ui;margin:5% auto;max-width:940px;padding:0 20px;background:white;color:#1b1b1b}
h1,h2{letter-spacing:-.04em;line-height:1.15}h2{margin-top:40px}
table{width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums}
td,th{padding:9px 6px;text-align:right;border-bottom:1px solid #ddd}
td:first-child,th:first-child{text-align:left}div{overflow:auto}
select{padding:8px;font:inherit;border-radius:6px;background:white}
a{color:#2563eb}u{text-decoration:underline #ef3021 2px;text-underline-offset:4px}
#spans td,#spans th{text-align:left;vertical-align:top;min-width:150px}#spans td:first-child{min-width:100px;font-size:14px}
</style>
<h1>Slop Sans</h1>
<img src="../docs/assets/benchmark.svg" style="width:100%" alt="Slop Sans and EcoGPT detection rates, listed below">
<h2>Passage detection</h2>
<p>Each model gets a separate cutoff for each row, allowing at most one false alarm per 100 human passages. The last column uses the fixed cutoff in the editor instead. The 490 additional pairs come from reserved HAPE documents. They are separate from the six-source development benchmark. The last row excludes pairs sharing any 14-word sequence with training or calibration passages.</p>
<div><table><tr><th>Corpus</th><th>Pairs</th><th>Slop Sans recall</th><th>EcoGPT recall</th><th>Human flags in editor</th></tr>"""
]
for name in [
    "all",
    "HC3",
    "cnn",
    "dialogsum",
    "imdb",
    "pubmed",
    "science",
    "reserve",
    "reserve_clean",
]:
    row = ranking[name]
    n = row["ss03"]["pairs"]
    title = {
        "all": "Six sources",
        "reserve": "HAPE reserve",
        "reserve_clean": "HAPE without overlap",
    }.get(name, name)
    parts.append(
        f"""<tr><td>{title}</td><td>{n}</td><td>{row["ss03"]["recall"]:.1%}</td><td>{row["EcoGPT"]["recall"]:.1%}</td><td>{row["fixed_cutoff"]["human"]}/{n}</td></tr>"""
    )
pooled = ranking["all"]
same = pooled["matched_budget"]
reserve = ranking["reserve_clean"]["matched_budget"]
lo, hi = pooled["recall_difference_95pct"]["EcoGPT"]
fixed = pooled["fixed_cutoff"]
parts.append(f"""</table></div>
<p>At equal human flag counts, Slop Sans caught {same["ss03"]["detected"]:,} machine passages and EcoGPT caught {same["EcoGPT"]["detected"]:,} on the six sources ({same["ss03"]["human"]} false alarms each). On the filtered reserve they caught {reserve["ss03"]["detected"]} and {reserve["EcoGPT"]["detected"]} respectively ({reserve["ss03"]["human"]} false alarms each). We used the six sources during selection. The paired 95% interval for the six-source recall difference spans {lo*100:+.1f} to {hi*100:+.1f} percentage points.</p>
<p>The editor uses a fixed cutoff. On the six sources it caught {fixed["detected"]:,} of {pooled["ss03"]["pairs"]:,} machine passages and flagged {fixed["human"]} human passages. A style signal cannot establish authorship. Reference scores come from <a href="https://huggingface.co/ecogpt/dualdet-v3-9b">DualDet</a> by <a href="https://ecogpt.com">EcoGPT</a>.</p>
<h2>Phrase highlighting</h2>""")
parts.append(
    f"<p>{len(rows)} synthetic sentences after excluding repeats from earlier sets. We used one set to develop phrase rules. This table measures regression coverage. A full match covers the entire target, even if it underlines extra words. Overlap includes partial hits. The reference model only produces document scores.</p>"
)
parts.append(
    "<div><table><tr><th>Font</th><th>Full match</th><th>Overlap</th><th>False alarms</th></tr>"
)
positives = sum(bool(r["target"]) for r in rows)
counts = [sum(r[k] for r in rows) for k in ("hit", "partial", "false_alarm")]
parts.append(
    f"<tr><td>Slop Sans</td><td>{counts[0]}/{positives}</td><td>{counts[1]}/{positives}</td><td>{counts[2]}/{len(rows) - positives}</td></tr>"
)
parts.append("""</table></div><h2>Inspect the underlines</h2>
<label>Show <select onchange="filterRows(this.value)"><option value="">All sentences</option><option>Miss</option><option>Partial</option><option>False alarm</option><option>Full</option><option>Clear</option></select></label>
<div><table id="spans"><thead><tr><th>Result</th><th>Target</th><th>Slop Sans</th></tr></thead><tbody>""")
for b in rows:
    label = (
        "Full"
        if b["hit"]
        else "Partial"
        if b["partial"]
        else "Miss"
        if b["target"]
        else "False alarm"
        if b["false_alarm"]
        else "Clear"
    )
    parts.append(
        f"""<tr data-result="{label}"><td>{label}<br>{escape(b["genre"])}</td><td>{escape(b["target"]) or "—"}</td><td>{marked(b["rendered"])}</td></tr>"""
    )
parts.append("""</tbody></table></div><script>
function filterRows(v){document.querySelectorAll('[data-result]').forEach(r=>r.hidden=!!v&&r.dataset.result!==v)}
</script></html>""")
(base / "report.html").write_text("\n".join(parts))
