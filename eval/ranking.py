"""Compare quantized scores, actual font shaping and EcoGPT on paired passages."""

import hashlib
import json
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
import numpy as np
import uharfbuzz as hb
from playwright.sync_api import sync_playwright
from sklearn.feature_extraction.text import CountVectorizer
from sklearn.metrics import roc_auc_score
from fidelity import heldout
from score import clean, render


def metrics(scores):
    scores = np.asarray(scores)
    human, ai = scores[::2], scores[1::2]
    limit = np.sort(human)[::-1][len(human) // 100]
    return dict(
        auc=round(roc_auc_score(np.arange(len(scores)) % 2, scores), 5),
        human=int(sum(human > limit)),
        detected=int(sum(ai > limit)),
        recall=round(float(np.mean(ai > limit)), 5),
        pairs=len(ai),
    )


def interval(a, b):
    # Paired bootstrap, reselecting the 1% cutoff inside each draw.
    n = len(a) // 2
    draws = np.random.default_rng(703).integers(0, n, (2000, n))

    def recall(s):
        humans = s[::2][draws]
        cutoff = -np.partition(-humans, n // 100, axis=1)[:, n // 100]
        return (s[1::2][draws] > cutoff[:, None]).mean(axis=1)

    return np.quantile(recall(a) - recall(b), [0.025, 0.975]).round(5).tolist()


def predict(samples, model):
    w = model["weights"]
    v = CountVectorizer(
        analyzer="char", lowercase=False, ngram_range=(1, 6), vocabulary=list(w)
    )
    return v.transform(samples) @ list(w.values())


def reserve():
    data = Path(".cache/reserve.json").read_bytes()
    ref = json.loads(Path("eval/ecogpt-reserve.json").read_text())
    assert hashlib.sha256(data).hexdigest() == ref["sha256"]
    docs = [s for pair in json.loads(data) for s in pair]
    return docs, 1 - np.array(ref["human"])


def verify_batch(docs):
    font = hb.Font(hb.Face(Path("dist/SlopSans.ttf").read_bytes()))
    native = [
        render(font, clean(s), True, "ss03") - render(font, clean(s), False)
        for s in docs
    ]
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome")
        page = browser.new_page()
        page.goto(Path("dist/index.html").resolve().as_uri())
        page.evaluate("document.fonts.ready")
        assert page.locator("#model").input_value() == "rank"
        web = page.evaluate(
            """docs=>docs.map(t=>scoreDocument(cleanPassage(t),'ss03'))""", docs
        )
        assert np.array_equal(web, native)
        browser.close()
    return native


def main():
    for name, expected in {
        "docs": "61903605b2806bc50e813ca8680ac5e9faeb7bed6fe5867965dcb39cf0692675",
        "transfer": "ab21e9ac56e01df57630aa30d6a5c938af26d2fc38fdbf15a840cf8921a86a13",
    }.items():
        assert (
            hashlib.sha256(Path(f".cache/slop-{name}.json").read_bytes()).hexdigest()
            == expected
        )
    g, docs, teacher, _ = heldout()
    extra, ref = reserve()
    docs.extend(extra)
    samples = list(map(clean, docs))
    scores = {"EcoGPT": np.r_[teacher, ref]}
    for tag, path in [
        ("ss01", "source/model.json"),
        ("ss02", "training/v2.json"),
        ("ss03", "source/rank.json"),
    ]:
        model = json.loads(Path(path).read_text())
        scores[tag] = predict(samples, model)
    cutoff = model["threshold"]
    with ProcessPoolExecutor(max_workers=4) as pool:
        batches = [list(x) for x in np.array_split(np.asarray(docs, dtype=object), 4)]
        native = np.concatenate(list(pool.map(verify_batch, batches)))
        assert np.array_equal(native, scores["ss03"])
    groups = np.r_[g, np.repeat("reserve", len(extra))]
    results = {}
    overlap = json.loads(Path(".cache/reserve-overlap.json").read_text())
    for domain in ["all", *sorted(set(groups)), "reserve_clean"]:
        mask = (groups == domain) if domain != "all" else groups != "reserve"
        if domain == "reserve_clean":
            mask = groups == "reserve"
            for i in overlap:
                start = len(teacher) + 2 * i
                mask[start : start + 2] = False
        result = {k: metrics(s[mask]) for k, s in scores.items()}
        # Tied scores can leave some of the 1% budget unused. Also compare
        # both models at the smaller achieved number of human flags.
        budget = min(result[tag]["human"] for tag in ("EcoGPT", "ss03"))
        matched = {}
        for tag in ("EcoGPT", "ss03"):
            raw = scores[tag][mask]
            decision = raw > np.sort(raw[::2])[::-1][budget]
            matched[tag] = dict(
                human=int(sum(decision[::2])), detected=int(sum(decision[1::2]))
            )
        result["matched_budget"] = matched
        shipped = scores["ss03"][mask] >= cutoff
        result["fixed_cutoff"] = dict(
            cutoff=cutoff,
            human=int(sum(shipped[::2])),
            detected=int(sum(shipped[1::2])),
        )
        result["recall_difference_95pct"] = {
            name: interval(scores["ss03"][mask], scores[name][mask])
            for name in ("ss01", "ss02", "EcoGPT")
        }
        results[str(domain)] = result
    print(results["all"], results["reserve"], results["reserve_clean"])
    results["reserve_overlap_pair_indices"] = overlap
    Path("eval/ranking.json").write_text(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
