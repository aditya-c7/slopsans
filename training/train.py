"""Fit sparse character weights for additive OpenType positioning."""

import json
import re
from pathlib import Path

import numpy as np
from corpus import abstracts, hape, mage, pairs
from sklearn.feature_extraction.text import CountVectorizer
from sklearn.metrics import roc_auc_score
from sklearn.preprocessing import normalize
from sklearn.svm import LinearSVC


def encode(text):
    text = re.sub("[0-9]+", "0", text.replace(r"\n", " "))
    return (
        " " + re.sub(" +", " ", re.sub("[^a-zA-Z0 ,.'?!:;-]+", " ", text)).strip() + " "
    )


def split():
    all_qa = pairs()
    qa = all_qa[500:]
    academic = list(abstracts())
    dev = mage("valid")
    train = mage("train") + academic[500:]
    dev += academic[:500]
    parallel = list(hape())
    dev += [row for group in parallel[500:800] for row in group]
    train += [
        row
        for group in parallel[800:]
        for row in group
        if min(len(s.split()) for s in row) > 60
    ]
    holdout = {s for pair in all_qa[:1000] + dev for s in pair}
    train = [pair for pair in train + qa[500:] if not holdout.intersection(pair)]
    return qa[:500] + dev, train


def main():
    dev, train = split()
    data = dev + train
    cut = len(dev) * 2
    print(len(dev), len(train), flush=True)
    texts = [encode(s) for pair in data for s in pair]
    y = np.tile([0, 1], len(data))
    vectorizer = CountVectorizer(
        analyzer="char", lowercase=False, ngram_range=(1, 6), min_df=100
    )
    matrix = vectorizer.fit_transform(texts[cut:])
    vocab = vectorizer.get_feature_names_out()
    dev = vectorizer.transform(texts[:cut])
    print(matrix.shape, flush=True)

    def fit(x):
        return (
            LinearSVC(
                C=3, fit_intercept=False, dual=True, random_state=71, max_iter=2500
            )
            .fit(normalize(x), y[cut:])
            .coef_[0]
        )

    weights = fit(matrix)
    for limit in [16000, 26000]:
        selected = np.argsort(-abs(weights))[:limit]
        x = matrix[:, selected]
        w = fit(x)
        quant = np.rint(w * 32).astype(int)
        scores = dev[:, selected] @ quant
        threshold = int(np.sort(scores[::2])[-(cut // 200 + 1)]) + 1
        print(
            limit,
            roc_auc_score(y[:cut], scores),
            threshold,
            np.mean(scores[1::2] >= threshold),
            min(quant),
            max(quant),
            flush=True,
        )
        print(
            "QA",
            roc_auc_score(y[:1000], scores[:1000]),
            "Other genres",
            roc_auc_score(y[1000:cut], scores[1000:]),
            flush=True,
        )
        model = {v: int(c) for v, c in zip(vocab[selected], quant) if c}
        Path(f".cache/case{limit}.json").write_text(
            json.dumps({"threshold": threshold, "weights": model}, sort_keys=True)
        )


if __name__ == "__main__":
    main()
