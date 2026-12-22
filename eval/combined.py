"""Ensure the offline editor computes the same combined probabilities as sklearn."""

import json
from pathlib import Path

import numpy as np
from fidelity import heldout
from playwright.sync_api import sync_playwright

docs = heldout()[1]
expected = np.load(".cache/combined.npy")
with sync_playwright() as w:
    browser = w.chromium.launch(channel="chrome")
    page = browser.new_page(offline=True)
    page.goto(Path("dist/index.html").resolve().as_uri())
    page.select_option("#model", "combined")
    page.locator("#examples button").last.click()
    page.wait_for_function(
        "document.querySelector('output').textContent.includes('signal')"
    )
    actual = page.evaluate(
        """async docs=>{
        await document.fonts.ready
        return docs.map(d=>combinedScore(cleanPassage(d)))
    }""",
        docs,
    )
    browser.close()
assert len(expected) == len(docs) == len(actual)
assert np.max(abs(expected - actual)) < 1e-10
Path("eval/combined-scores.json").write_text(json.dumps(actual))
