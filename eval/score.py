"""Compare exact quantized decision values with both shaping engines."""

import hashlib
import json
import re
from pathlib import Path

import uharfbuzz as hb
from documents import rates
from playwright.sync_api import sync_playwright


def clean(s):
    for mark in "\u00ad\u200b\u200c\u200d\u2060\ufeff":
        s = s.replace(mark, "")
    for space in "\u00a0\u1680\u2000\u2001\u2002\u2003\u2004\u2005\u2006\u2007\u2008\u2009\u200a\u202f\u205f\u3000":
        s = s.replace(space, " ")
    s = s.replace("\u2010", "-").replace("\u2011", "-")
    s = " ".join(s.replace("’", "'").split()[:160])
    return (
        " "
        + re.sub(
            " +",
            " ",
            re.sub(
                "[^a-zA-Z0 ,.'?!:;-]+",
                " ",
                re.sub("[0-9]+", "0", s.replace("\\n", " ")),
            ),
        ).strip()
        + " "
    )


def render(font, text, active, feature="ss01"):
    b = hb.Buffer()
    b.add_str(text)
    b.guess_segment_properties()
    hb.shape(font, b, {"calt": False, feature: active, "kern": False})
    return sum(g.x_advance for g in b.glyph_positions)


def main():
    for name, expected in {
        "docs": "61903605b2806bc50e813ca8680ac5e9faeb7bed6fe5867965dcb39cf0692675",
        "transfer": "ab21e9ac56e01df57630aa30d6a5c938af26d2fc38fdbf15a840cf8921a86a13",
    }.items():
        assert (
            hashlib.sha256(Path(f".cache/slop-{name}.json").read_bytes()).hexdigest()
            == expected
        ), "EcoGPT reference order changed"
    model = json.loads(Path("source/model.json").read_text())
    data = json.loads(Path(".cache/slop-docs.json").read_text())
    sizes = json.loads(Path(".cache/groups.json").read_text())
    human = json.loads(Path("eval/ecogpt-human.json").read_text()) + json.loads(
        Path("eval/ecogpt-transfer.json").read_text()
    )
    sizes = {"HC3": len(data), **sizes}
    data += json.loads(Path(".cache/slop-transfer.json").read_text())
    assert sum(sizes.values()) == len(data) == len(human) // 2
    excluded = set(json.loads(Path("eval/exclusions.json").read_text()))
    domains = [name for name, size in sizes.items() for _ in range(size)]
    for i in excluded:
        sizes[domains[i]] -= 1
    data = [pair for i, pair in enumerate(data) if i not in excluded]
    human = [p for i, p in enumerate(human) if i // 2 not in excluded]
    samples = [clean(t) for pair in data for t in pair]
    weights = model["weights"]
    n_max = max(map(len, weights))
    scores = [
        sum(
            weights.get(t[i : i + n], 0)
            for n in range(1, n_max + 1)
            for i in range(len(t) - n + 1)
        )
        for t in samples
    ]
    print(rates(scores, model["threshold"]))
    font = hb.Font(hb.Face(Path("dist/SlopSans.ttf").read_bytes()))
    observed = [render(font, s, True) - render(font, s, False) for s in samples]
    assert observed == scores, list(zip(scores, observed))[:5]
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome")
        page = browser.new_page()
        page.goto(Path("dist/index.html").resolve().as_uri())
        web = page.evaluate(
            """async samples=>{
            await document.fonts.ready
            return samples.map(text=>window.scoreDocument(window.cleanPassage(text)))
        }""",
            [t for pair in data for t in pair],
        )
        from sklearn.feature_extraction.text import CountVectorizer

        old = json.loads(Path("training/v2.json").read_text())
        lookup = CountVectorizer(
            analyzer="char",
            lowercase=False,
            ngram_range=(1, 6),
            vocabulary=list(old["weights"]),
        )
        expected = (lookup.transform(samples) @ list(old["weights"].values())).tolist()
        conservative = [
            render(font, s, True, "ss02") - render(font, s, False) for s in samples
        ]
        assert conservative == expected
        assert (
            page.evaluate(
                """samples=>samples.map(text=>scoreDocument(cleanPassage(text),'ss02'))""",
                [t for pair in data for t in pair],
            )
            == expected
        )
        page.locator("#examples button").last.click()
        page.wait_for_function(
            "document.querySelector('output').textContent.includes('signal')"
        )
        page.screenshot(path="eval/long-passage.png", full_page=True)
        page.select_option("#model", "conservative")
        page.wait_for_function(
            "document.querySelector('output').textContent.includes('Conservative')"
        )
        page.locator("#erase").click()
        page.wait_for_function(
            "document.querySelector('output').textContent.includes('45+')"
        )
        browser.close()
    errors = [abs(x - y) for x, y in zip(scores, web)]
    disagreement = sum(
        (x >= model["threshold"]) != (y >= model["threshold"])
        for x, y in zip(scores, web)
    )
    print("Max error", max(errors), "decision disagreements", disagreement)
    assert max(errors) == 0
    at = 0
    results = {
        "pooled": {
            "pairs": len(data),
            "SlopSans": rates(observed, model["threshold"]),
            "EcoGPT": rates([1 - p for p in human], 0.5),
        }
    }
    for name, length in sizes.items():
        end = at + 2 * length
        results[name] = {
            "pairs": length,
            "SlopSans": rates(observed[at:end], model["threshold"]),
            "EcoGPT": rates([1 - x for x in human[at:end]], 0.5),
        }
        print(name, results[name])
        at = end
    Path("eval/score.json").write_text(
        json.dumps(
            {
                "test_pairs": len(data),
                "max_error": max(errors),
                "disagreements": disagreement,
                "v2_exact_matches": len(conservative),
                "by_domain": results,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
