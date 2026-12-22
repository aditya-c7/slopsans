# [![Slop Sans by Context.dev — a pen draws a red squiggle across an open book](docs/assets/slop-sans.png)](https://slopsans.vercel.app/)

<p align="center">
  <strong>A font that underlines AI clichés as you type.</strong><br>
  Paste a draft, spot the stock phrases, and decide what sounds like you.
</p>

<p align="center">
  <a href="https://slopsans.vercel.app/"><strong>Open playground</strong></a> ·
  <a href="https://slopsans.vercel.app/film/">Watch Spare Key (1:14)</a> ·
  <a href="#install">Install</a> ·
  <a href="#benchmarks">Benchmarks</a> ·
  <a href="DESIGN.md">How it works</a>
</p>

<p align="center">
  <a href="https://link.context.dev/linkedingh"><picture><source media="(max-width: 500px)" srcset="https://shieldcn.dev/badge/Follow_us_on_LinkedIn-0A66C2.svg?size=xs&amp;fontSize=9.25&amp;font=roboto&amp;padX=3&amp;iconSize=9&amp;gap=2&amp;logoColor=fff&amp;logo=ri:FaLinkedin"><img alt="Follow us on LinkedIn" src="https://shieldcn.dev/badge/Follow_us_on_LinkedIn-0A66C2.svg?size=xs&amp;logoColor=fff&amp;logo=ri:FaLinkedin"></picture></a>
  <a href="https://link.context.dev/xgh"><picture><source media="(max-width: 500px)" srcset="https://shieldcn.dev/badge/Follow_us_on_X-000000.svg?size=xs&amp;fontSize=9.25&amp;font=roboto&amp;padX=3&amp;iconSize=9&amp;gap=2&amp;logoColor=fff&amp;logo=x"><img alt="Follow us on X" src="https://shieldcn.dev/badge/Follow_us_on_X-000000.svg?size=xs&amp;logoColor=fff&amp;logo=x"></picture></a>
  <a href="https://link.context.dev/contextgh"><picture><source media="(max-width: 500px)" srcset="https://shieldcn.dev/badge/Visit_Context.dev-2563EB.svg?size=xs&amp;fontSize=9.25&amp;font=roboto&amp;padX=3&amp;iconSize=9&amp;gap=2&amp;logoColor=fff&amp;logo=data:image/svg%2Bxml;base64%2CPHN2ZyB2aWV3Qm94PSIwIDAgNzcyLjMyIDUzMS4yIj48cGF0aCBmaWxsLXJ1bGU9ImV2ZW5vZGQiIGQ9Ik0yODcuNTYsMEg3NDUuMjZBMjcuMDYsMjcuMDYsMCwwLDEsNzcyLjMyLDI3LjA2VjQ4NC43N0EyNy4wNiwyNy4wNiwwLDAsMSw3NDUuMjYsNTExLjgzSDI4NC41MUEyNC4wMSwyNC4wMSwwLDAsMSwyNjAuNSw0ODcuODJWMjcuMDZBMjcuMDYsMjcuMDYsMCwwLDEsMjg3LjU2LDBaTTI2MC41LDM1OC4yOGExNTMuNTUsMTUzLjU1LDAsMSwwLDMwNy4xLDBhMTUzLjU1LDE1My41NSwwLDEsMCwtMzA3LjEsMFoiLz48Y2lyY2xlIGN4PSIxNTMuNTUiIGN5PSIzNzcuNjQiIHI9IjE1My41NSIvPjwvc3ZnPg%3D%3D"><img alt="Visit Context.dev" src="https://shieldcn.dev/badge/Visit_Context.dev-2563EB.svg?size=xs&amp;logoColor=fff&amp;logo=data:image/svg%2Bxml;base64%2CPHN2ZyB2aWV3Qm94PSIwIDAgNzcyLjMyIDUzMS4yIj48cGF0aCBmaWxsLXJ1bGU9ImV2ZW5vZGQiIGQ9Ik0yODcuNTYsMEg3NDUuMjZBMjcuMDYsMjcuMDYsMCwwLDEsNzcyLjMyLDI3LjA2VjQ4NC43N0EyNy4wNiwyNy4wNiwwLDAsMSw3NDUuMjYsNTExLjgzSDI4NC41MUEyNC4wMSwyNC4wMSwwLDAsMSwyNjAuNSw0ODcuODJWMjcuMDZBMjcuMDYsMjcuMDYsMCwwLDEsMjg3LjU2LDBaTTI2MC41LDM1OC4yOGExNTMuNTUsMTUzLjU1LDAsMSwwLDMwNy4xLDBhMTUzLjU1LDE1My41NSwwLDEsMCwtMzA3LjEsMFoiLz48Y2lyY2xlIGN4PSIxNTMuNTUiIGN5PSIzNzcuNjQiIHI9IjE1My41NSIvPjwvc3ZnPg%3D%3D"></picture></a>
</p>

[![Typing “Let that sink in” triggers a red squiggle. Extending it to “Let that sink into the sand” clears the line.](docs/assets/demo.gif)](https://slopsans.vercel.app/)

Type **Let that sink in**. Now add **to the sand** directly after the last letter. The underline disappears as soon as “in” becomes “into.”

The font does this with OpenType contextual alternates. The playground keeps your text in the browser. The [offline editor](dist/index.html) also has optional passage scorers distilled from [DualDet-v3-9B](https://huggingface.co/ecogpt/dualdet-v3-9b) by [EcoGPT](https://ecogpt.com).

## Install

**On your computer**, download [SlopSans.ttf](https://github.com/context-dot-dev/slopsans/raw/main/dist/SlopSans.ttf), open it, and choose **Install**. Select a draft in an editor that supports contextual alternates and switch its font to Slop Sans. Switch back to your usual typeface when you're done.

**On the web**, put [SlopSans.woff2](dist/SlopSans.woff2) beside your stylesheet.

```css
@font-face {
  font-family: "Slop Sans";
  src: url("./SlopSans.woff2") format("woff2");
}

.draft {
  font-family: "Slop Sans", sans-serif;
  font-feature-settings: "calt" 1;
  letter-spacing: normal;
  line-height: 1.5;
}
```

Chrome on macOS is the tested reference. Some apps disable contextual alternates, split phrases at line breaks, or display the underline in monochrome.

## Run locally

For the blank Next.js playground, run these commands from the repository root with Node.js 24.

```sh
cd playground
npm ci
npm run dev
```

Open [localhost:3000](http://localhost:3000). The app copies the font, film, and captions from `dist/` at startup. Run `npm run build` for a static site in `playground/out/`.

For the full offline editor, open `dist/index.html` in Chrome after cloning the repository. Choose **Tech** to try a longer sample. The optional MiniLM model loads only when selected.

## Benchmarks

We tested 432 distinct synthetic English sentences. Each positive example had a specific phrase we wanted to underline.

| What the font did | Count |
| --- | ---: |
| Underlined the entire target phrase | 131 of 215 |
| Underlined only part of the target | 25 of 215 |
| Missed the target entirely | 59 of 215 |
| Flagged a control sentence | 4 of 217 |

A full match can include extra words. The font missed our 75% full-coverage goal. The [evaluation report](eval/report.html) includes individual examples.

Separately, the v3 **passage scorer** agreed with EcoGPT on 85.4% of 3,700 held-out passages, up from 61.4% for v2. At its default cutoff, v3 also flagged 45.7% of human passages. Agreement measures how often two models make the same decision. Neither a score nor an underline establishes authorship.

[Training and evaluation methods](DESIGN.md) · [Raw scores](eval/fidelity.json) · [Film download](dist/Spare-Key.mp4) · [English captions](dist/Spare-Key.vtt)

## Credits

Slop Sans uses [Inter](https://github.com/rsms/inter) outlines under the [SIL Open Font License](dist/OFL.txt). Keep the [EcoGPT attribution license](dist/EcoGPT-LICENSE.txt) and [third-party notices](dist/ThirdPartyNotices.txt) with redistributed files. The film uses a fictional example and synthetic narration.
