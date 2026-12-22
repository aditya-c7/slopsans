"""Run offline Chrome on every test input. Check model drift, old results after edits and file loading."""

import asyncio
import json
from pathlib import Path

import numpy as np
from playwright.async_api import async_playwright


async def main():
    docs = [
        t
        for suffix in ("docs", "transfer")
        for pair in json.loads(Path(f".cache/slop-{suffix}.json").read_text())
        for t in pair
    ]
    original = np.array(json.loads(Path("eval/neural-scores.json").read_text()))
    async with async_playwright() as w:
        browser = await w.chromium.launch(
            channel="chrome", args=["--disable-background-timer-throttling"]
        )

        async def worker(k):
            page = await browser.new_page(offline=True)
            await page.goto(Path("dist/index.html").resolve().as_uri())
            await page.select_option("#model", "neural")
            await page.locator("#examples button").last.click()
            await page.wait_for_function(
                "document.querySelector('output').textContent.includes('signal')"
            )
            if k == 0:
                await page.screenshot(path="eval/neural.png", full_page=True)
                await page.click("#erase")
                await page.wait_for_function(
                    "document.querySelector('output').textContent.includes('45+')"
                )
            out = await page.evaluate(
                """async docs=>{
                const scores=[]
                for (const doc of docs) scores.push(await neuralScore(passage(doc)))
                return scores
            }""",
                docs[k::6],
            )
            await page.close()
            return out

        values = np.zeros(len(docs))
        for i, row in enumerate(await asyncio.gather(*(worker(k) for k in range(6)))):
            values[i::6] = row
        await browser.close()
    assert np.isfinite(values).all() and values.min() >= 0 and values.max() <= 1
    Path("eval/offline-scores.json").write_text(json.dumps(values.tolist()))
    diff = abs(values - original)
    agreement = np.mean((values >= 0.5) == (original >= 0.5))
    print("Export agreement", agreement, "MAE", diff.mean(), "max", diff.max())
    assert agreement > 0.98 and diff.mean() < 0.02


if __name__ == "__main__":
    asyncio.run(main())
