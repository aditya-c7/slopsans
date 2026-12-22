"""Render the head-to-head report from the measured font output."""

import json
import re
from html import escape
from pathlib import Path

base = Path(__file__).parent


def load(file):
    return json.loads((base / file).read_text())


ranking = load("ranking.json")
scores = load("score.json")
fidelity = load("fidelity.json")
old_texts = {
    r["text"].casefold()
    for name in ("blind", "validation", "final", "release")
    for r in load(name + ".json")
}
rows = []
seen = set(old_texts)
for name in ("unseen", "extra"):
    original = load("original-" + name + ".json")[name]
    candidate = load("SlopSans-" + name + ".json")[name]
    for before, after in zip(original, candidate, strict=True):
        assert before["text"] == after["text"] and before["target"] == after["target"]
        if after["text"].casefold() in seen:
            continue
        seen.add(after["text"].casefold())
        rows.append((before, after))


def marked(s):
    return re.sub(r"\[([^\]]+)\]", r"<u>\1</u>", escape(s))


parts = [
    """<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Slop Sans evaluation</title>
<style>
body{font:16px/1.55 system-ui;margin:5% auto;max-width:940px;padding:0 20px;background:#faf9f6;color:#1b1b1b}
h1,h2{letter-spacing:-.04em;line-height:1.15}h2{margin-top:40px}
table{width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums}
td,th{padding:9px 6px;text-align:right;border-bottom:1px solid #ddd}
td:first-child,th:first-child{text-align:left}div{overflow:auto}
select{padding:8px;font:inherit;border-radius:6px;background:white}
a{color:#914025}u{text-decoration:underline #ef3021 2px;text-underline-offset:4px}
#spans td,#spans th{text-align:left;vertical-align:top;min-width:150px}#spans td:first-child{min-width:100px;font-size:14px}
</style>
<h1>Slop Sans 3.1</h1>
<h2>Passage detection</h2>
<p>Each model gets a separate cutoff for each row, allowing at most one false alarm per 100 human passages. The last column uses the fixed cutoff in the editor instead. The 490 additional pairs come from reserved HAPE documents. They are separate from the six-source development benchmark. The last row excludes pairs sharing any 14-word sequence with training or calibration passages.</p>
<div><table><tr><th>Corpus</th><th>Pairs</th><th>v3.0 recall</th><th>v3.1 recall</th><th>EcoGPT recall</th><th>Human flags in editor</th></tr>"""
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
        f"""<tr><td>{title}</td><td>{n}</td><td>{row["ss01"]["recall"]:.1%}</td><td>{row["ss03"]["recall"]:.1%}</td><td>{row["EcoGPT"]["recall"]:.1%}</td><td>{row["fixed_cutoff"]["human"]}/{n}</td></tr>"""
    )
parts.append("""</table></div>
<h2>How closely did v3.0 match EcoGPT?</h2>
<p>Reference scores powered by <a href="https://ecogpt.com">EcoGPT</a> using <a href="https://huggingface.co/ecogpt/dualdet-v3-9b">DualDet-v3-9B</a>. We distilled passage scores from this model. All scorers saw the same 3,700 passages, capped at 160 words. Agreement compares decisions at a teacher score of 0.5. Misses and extra flags are relative to EcoGPT. MAE is the average absolute score difference. Intervals resample pairs.</p>
<div><table><tr><th>Model</th><th>Agreement</th><th>95% interval</th><th>Misses</th><th>Extra flags</th><th>MAE</th></tr>""")
for name, item in fidelity["all"].items():
    if name == "EcoGPT":
        continue
    lo, hi = item["agreement_interval"]
    error = "—" if item["mae"] is None else f"{item['mae']:.3f}"
    parts.append(
        f"<tr><td>{name}</td><td>{item['agreement']:.1%}</td><td>{lo:.1%}–{hi:.1%}</td><td>{item['missed']}</td><td>{item['extra']}</td><td>{error}</td></tr>"
    )
parts.append("""</table></div><p>In the following historical tables, Font refers to v3.0 and conservative refers to v2. The combined classifier and MiniLM run separately in the editor. The original v2 cutoff was chosen for low false alarms. Recalibration changes its cutoff and score scale using the same validation set as the new font.</p>
<h2>How often do we flag human writing?</h2>
<div><table><tr><th>Model</th><th>Human flagged</th><th>AI flagged</th><th>Recall at 1% false alarms</th><th>AUC</th></tr>""")
for name, item in fidelity["all"].items():
    parts.append(
        f"<tr><td>{name}</td><td>{item['human_flags'] / 1850:.1%}</td><td>{item['ai_flags'] / 1850:.1%}</td><td>{item['recall_at_1pct']:.1%}</td><td>{item['auc']:.4f}</td></tr>"
    )
parts.append("""</table></div><h2>Results by source</h2>
<p>Agreement uses the same cutoffs across sources. Recall shows the share of AI passages caught while flagging at most 1% of human passages. Recall uses a separate threshold for each row. AUC measures ranking across thresholds.</p>
<div><table><tr><th>Corpus</th><th>Passages</th><th>Font recall</th><th>EcoGPT recall</th><th>Font agreement</th><th>MiniLM agreement</th></tr>""")
names = {
    "pooled": "All",
    "HC3": "HC3 answers",
    "science": "COAI abstracts",
    "cnn": "CNN news",
    "dialogsum": "Dialogue summaries",
    "imdb": "IMDb reviews",
    "pubmed": "PubMed",
}
for key, item in scores["by_domain"].items():
    comparisons = fidelity["all" if key == "pooled" else key]
    a, b = item["SlopSans"], item["EcoGPT"]
    parts.append(
        f"""<tr><td>{names[key]}</td><td>{item["pairs"] * 2}</td><td>{a["recall_at_1pct"]:.1%}</td><td>{b["recall_at_1pct"]:.1%}</td><td>{comparisons["Font"]["agreement"]:.1%}</td><td>{comparisons["MiniLM offline"]["agreement"]:.1%}</td></tr>"""
    )
parts.append("</table></div><h2>Phrase highlighting</h2>")
parts.append(
    f"<p>{len(rows)} synthetic sentences after excluding repeats from earlier sets. We used one set to develop phrase rules. This table measures regression coverage. A full match covers the entire target, even if it underlines extra words. Overlap includes partial hits. The reference model only produces document scores.</p>"
)
parts.append(
    "<div><table><tr><th>Font</th><th>Full match</th><th>Overlap</th><th>False alarms</th></tr>"
)
for title, group in zip(["Original", "Version 3.1"], zip(*rows)):
    positives = sum(bool(r["target"]) for r in group)
    counts = [sum(r[k] for r in group) for k in ("hit", "partial", "false_alarm")]
    print(title, counts, positives, len(group) - positives)
    parts.append(
        f"<tr><td>{title}</td><td>{counts[0]}/{positives}</td><td>{counts[1]}/{positives}</td><td>{counts[2]}/{len(group) - positives}</td></tr>"
    )
parts.append("""</table></div><h2>Inspect the underlines</h2>
<label>Show <select onchange="filterRows(this.value)"><option value="">All sentences</option><option>Miss</option><option>Partial</option><option>False alarm</option><option>Full</option><option>Clear</option></select></label>
<div><table id="spans"><thead><tr><th>Result</th><th>Target</th><th>Original</th><th>Version 3.1</th></tr></thead><tbody>""")
for a, b in rows:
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
        f"""<tr data-result="{label}"><td>{label}<br>{escape(b["genre"])}</td><td>{escape(b["target"]) or "—"}</td><td>{marked(a["rendered"])}</td><td>{marked(b["rendered"])}</td></tr>"""
    )
parts.append("""</tbody></table></div><script>
function filterRows(v){document.querySelectorAll('[data-result]').forEach(r=>r.hidden=!!v&&r.dataset.result!==v)}
</script></html>""")
(base / "report.html").write_text("\n".join(parts))
