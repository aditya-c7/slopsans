# Slop Sans 3

[Try the offline editor](dist/index.html) · [Inspect the evaluation](eval/report.html)

Open index.html in Chrome and select Tech for a longer example. The TTF is installable. Serve the WOFF2 for web use with normal letter spacing and contextual alternates enabled. Keep OFL.txt and EcoGPT-LICENSE.txt with the font. Keep ThirdPartyNotices.txt with the offline model.

**Passage scorers distilled from [DualDet-v3-9B](https://huggingface.co/ecogpt/dualdet-v3-9b) by [EcoGPT](https://ecogpt.com).** This is an independent project.

## What the font does

- OpenType contextual alternates (GSUB calt) underline English clichés as you type. The compiler expands curated templates, mines phrases from paired corpora and fits a small Naive Bayes model to labeled word pairs. COLR paints the red lines with a monochrome fallback. No script is needed for highlighting.
- Stylistic set 1 (GPOS ss01) computes a separate linear document score. Each matching character sequence changes the advance width by a learned integer weight. The editor preprocesses up to 160 words, measures a hidden copy with ss01 off and on, and compares the difference to the calibrated cutoff. This runs locally. The conservative option uses the previous classifier via ss02. Leave both sets off in visible text. Other editors would need to implement the same measurement to display a passage result.
- Font + local classifier combines both measured widths and the cleaned character and word counts using 55 small trees in combined.js. The trees were fitted on the calibration split.
- MiniLM runs separately in the offline editor. Selecting it loads a 44 MiB local bundle containing the model, tokenizer and ONNX Runtime Web. It never changes the underlines.
- The UI requests 45 or more words. It checks only the first 160. Shorter passages still get highlights. A flag is a style cue, never proof of authorship. The score can disagree with the underlines.
- Chrome on macOS was tested. Other apps can disable substitutions or split shaping runs at line wraps or formatting changes. Inter Regular supplies the outlines. The font replaces its layout tables, including its kerning and ligatures.

## Evidence

The 99% agreement goal remains open. On 3,700 held-out passages, decision agreement with EcoGPT rose from 61.4% for v2 to 74.0% for recalibrated v2, 85.4% for the new font, 86.7% with the local classifier and 87.5% for offline MiniLM. Agreement comes at a cost. The new font flagged 45.7% of human passages at its default cutoff. MiniLM flagged 53.7%, EcoGPT 35.5% and conservative mode 3.4%. At a matched 1% human false alarm rate, recall was 9.7% for the new font, 26.6% with the classifier, 33.1% for offline MiniLM, 43.2% for conservative mode and 61.0% for EcoGPT.

The [report](eval/report.html) compares 1,850 human and 1,850 machine-written passages. The reference score is one minus the human origin probability. For the 1% comparison, the evaluator sets a separate cutoff for each model on the same human examples, with ties excluded. Each row is recalibrated, including the pooled row. These cutoffs measure ranking at a fixed false-positive budget. They differ from the editor’s fixed cutoff, which was set on development data. The raw counts in [score.json](eval/score.json) use that fixed cutoff and 0.5 for EcoGPT. Five pairs were dropped from both sides because a normalized scientific text repeated training or calibration data. Two short abstracts were scored directly below the UI length minimum.

The four earlier phrase sets are development data. The two synthetic sets contain 440 examples. The report excludes eight repeated sentences. Of 215 positives, version 3 covered 131 in full and 25 partially. It flagged 4 of 217 controls. This misses the 75% full-span target. The old acceptance check intentionally exits nonzero for both new sets. Full coverage allows additional underlining. The 83 exact cases check both boundaries, character preservation and advances.

## Training and evaluation data

We scored 119,144 training passages and 7,424 validation passages with DualDet-v3-9B using BF16 on Modal H100s. Group splits and normalized-text deduplication exclude the evaluation passages. The font fits a linear regressor to soft probabilities or clipped logits, prunes character sequences of lengths one through six, refits and quantizes to integer weights. We chose the 30,000-feature probability model by validation agreement minus 0.3 times mean absolute error. An affine calibration supplies the cutoff and score temperature. The input keeps case and replaces runs of digits with a zero.

We also fine-tuned [all-MiniLM-L6-v2](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2) for three epochs on the same soft labels. The second checkpoint won on the same validation criterion. It uses at most 320 WordPiece tokens. The offline export quantizes matrix rows to int8 and computes in float32. The GPU evaluation uses the unquantized checkpoint. We inspected earlier benchmark runs during development. The comparison uses withheld texts and is exploratory. Training overlap for the third-party reference is unknown.

- [HC3, Guo et al.](https://huggingface.co/datasets/Hello-SimpleAI/HC3) supplied human and ChatGPT answers. The split uses normalized question hashes, with 500 pairs each for evaluation and calibration.
- [MAGE, Li et al.](https://huggingface.co/datasets/yaful/MAGE/blob/main/README.md) supplied multi-genre training and validation examples and a separate GPT-4 test across news, dialogue, reviews and medical abstracts.
- [Human–AI Parallel Corpus](https://huggingface.co/datasets/browndw/human-ai-parallel-corpus/blob/main/README.md) supplied parallel continuations. Source documents stay together.
- [ChatGPT Research Abstracts, Nicolai Sivesind](https://huggingface.co/datasets/NicolaiSivesind/ChatGPT-Research-Abstracts/blob/main/README.md) supplied real and generated abstracts for training and calibration.
- [COAI](https://huggingface.co/datasets/coai/ai-text-detection-benchmark) supplied the scientific abstract comparison. The classes are balanced, with no claim that adjacent rows cover the same topic.

## Reproduce

Use Python 3.12, uv and Google Chrome. The normal build uses saved weights and needs no GPU.

```sh
uv venv --python 3.12
uv pip install -r requirements.txt
source .venv/bin/activate
mkdir -p .cache
python build.py
python eval/browser.py
for setname in blind validation final release unseen extra
do
  python eval/check.py dist/SlopSans.ttf --"$setname"
done
```

For the full comparison, the corpus scripts download pinned benchmark inputs. Saved EcoGPT probabilities are checked against the ordered input hashes. The score check compares Python, TTF in HarfBuzz, and WOFF2 in Chrome.

```sh
python training/corpus.py
python training/transfer.py
python eval/score.py
python eval/neural.py
python eval/fidelity.py  # exits nonzero below the 99% agreement target
python eval/report.py
```

Saved teacher probabilities in training/ecogpt-probabilities.json are tied to the ordered training input hash. Refitting the font and combined classifier requires no GPU. Run the corpus scripts first, then use the commands below.

```sh
python training/supervision.py
python training/distill.py
python training/fit_student.py
cp .cache/student.json source/model.json
cp .cache/validation.json eval/distillation.json
python build.py
python training/combine.py
python eval/combined.py
```

To repeat GPU training, use an authorized Modal workspace. These commands upload public corpus passages to Modal and incur GPU and volume charges. The reference download uses a volume named slop-sans-models. Remove that volume once the model and scores are safely downloaded if it was created for this run. Local training needs several GB of RAM. The demo never calls Modal.

```sh
uvx modal run training/teacher.py --download
uvx modal run training/teacher.py --distill  # optional refresh of saved probabilities

uvx modal run training/neural.py --stage prepare
uvx modal run training/neural.py --stage train
uvx modal run training/neural.py --stage evaluate
mkdir -p .cache/neural
uvx modal volume get slop-sans-models student/model.safetensors .cache/neural/model.safetensors
npm install --ignore-scripts --prefix .cache/web onnxruntime-web@1.17.3
python training/export_neural.py
python training/package_neural.py
```

To regenerate the reference evaluation scores while the volume exists, run `uvx modal run training/teacher.py` and then repeat with `--transfer`. Run the full comparison again after any rebuild.
