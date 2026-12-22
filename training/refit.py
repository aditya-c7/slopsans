"""Distill feature selection, then refit the compact model on authorship labels."""

import json
from pathlib import Path

import numpy as np
from scipy.sparse import load_npz, vstack
from sklearn.feature_extraction.text import CountVectorizer
from sklearn.preprocessing import normalize
from sklearn.svm import LinearSVC
from sklearn.utils.sparsefuncs import inplace_csr_column_scale

from train import encode

cache = Path(".cache")


def augment(vocab):
    samples = []
    for i in range(16):
        for original, rewrite in json.loads(
            (cache / f"paraphrase-{i}.json").read_text()
        ):
            revised = " ".join(rewrite.split()[:160])
            if len(revised.split()) >= 60 and encode(original) != encode(revised):
                samples.extend([original, revised])
    v = CountVectorizer(
        analyzer="char",
        lowercase=False,
        ngram_range=(1, 6),
        vocabulary=list(vocab),
        dtype=np.float32,
    )
    return v.transform(map(encode, samples))


def fit(matrix, y, confidence, c):
    clf = LinearSVC(C=c, fit_intercept=False, dual=True, random_state=47, max_iter=500)
    return clf.fit(matrix, y, sample_weight=confidence).coef_[0]


def main():
    vocab = np.array(json.loads((cache / "vocab.json").read_text()))
    dev = load_npz(cache / "validation.npz")
    x = load_npz(cache / "distill.npz")
    y = np.arange(x.shape[0]) % 2
    human = np.array(json.loads((cache / "teacher-human.json").read_text()))[
        dev.shape[0] :
    ]
    # Give the most weight to examples where the teacher agrees with authorship.
    assert len(human) == len(y)
    confidence = 1 + 3 * abs(human - y)
    df = np.bincount(x.indices, minlength=x.shape[1])
    idf = 1 + np.log((len(y) + 1) / (df + 1))
    extra = augment(vocab)
    labels = np.arange(len(y) + extra.shape[0]) % 2
    weights = np.r_[confidence, np.full(extra.shape[0], 4)]

    def scaled(matrix, scale):
        result = matrix.copy()
        inplace_csr_column_scale(result, scale)
        return normalize(result, copy=False)

    # Rank candidates with milder frequency weighting than the compact refit.
    first = fit(
        vstack([scaled(x, np.sqrt(idf)), scaled(extra, np.sqrt(idf))]),
        labels,
        weights,
        0.125,
    )
    indices = np.argsort(-abs(first))[:48000]
    # In the final fit, use a smaller teacher bonus and equal weight for both
    # members of each paraphrase pair. Score only the retained features.
    subset = vstack([x[:, indices], extra[:, indices]])
    scale = idf[indices] ** 0.75
    weights = np.r_[1 + abs(human - y), np.full(extra.shape[0], 2)]
    coef = fit(scaled(subset, scale), labels, weights, 1) * scale
    quant = np.rint(coef * 440 / max(abs(coef))).astype(int)
    scores = dev[:, indices] @ quant
    cutoff = int(np.sort(scores[::2])[::-1][len(scores) // 200]) + 1
    model = dict(
        threshold=cutoff,
        weights={vocab[i]: int(w) for i, w in zip(indices, quant) if w},
    )
    print(len(labels), cutoff, np.mean(scores[1::2] >= cutoff))
    (cache / "rank.json").write_text(json.dumps(model))


if __name__ == "__main__":
    main()
