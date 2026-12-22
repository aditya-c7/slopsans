"""Fit the decision layer on held-out calibration scores from both font features."""

import json
from pathlib import Path

import numpy as np
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.feature_extraction.text import CountVectorizer
from sklearn.model_selection import KFold
from train import encode


def matrix(docs):
    def raw(path):
        weights = json.loads(Path(path).read_text())["weights"]
        v = CountVectorizer(
            analyzer="char",
            ngram_range=(1, 6),
            vocabulary=list(weights),
            lowercase=False,
        )
        return v.transform(docs) @ list(weights.values())

    return np.c_[
        raw("training/v2.json"),
        raw("source/model.json"),
        [len(x.strip()) for x in docs],
        [len(x.split()) for x in docs],
    ]


def fit():
    dev = json.loads(Path(".cache/student-input.json").read_text())[0]
    x = matrix(list(map(encode, dev)))
    y = (
        1
        - np.array(json.loads(Path(".cache/teacher-human.json").read_text()))[
            : len(dev)
        ]
    )
    model = HistGradientBoostingRegressor(
        max_iter=55,
        max_leaf_nodes=8,
        l2_regularization=2,
        min_samples_leaf=50,
        random_state=11,
    )
    pred = np.zeros(len(dev))
    for tr, te in KFold(5, shuffle=True, random_state=1).split(x):
        model.fit(x[tr], y[tr])
        pred[te] = model.predict(x[te])
    print(
        "CV", np.mean((pred >= 0.5) == (y >= 0.5)), np.mean(abs(pred - y)), flush=True
    )
    model.fit(x, y)
    trees = []
    for (tree,) in model._predictors:
        nodes = tree.nodes

        def serialize(i, nodes=nodes):
            node = nodes[i]
            if node["is_leaf"]:
                return float(node["value"])
            return [
                int(node["feature_idx"]),
                float(node["num_threshold"]),
                serialize(node["left"]),
                serialize(node["right"]),
            ]

        trees.append(serialize(0))
    Path("dist/combined.js").write_text(
        "const bias = "
        + str(float(model._baseline_prediction.item()))
        + "\nconst trees = "
        + json.dumps(trees, separators=(",", ":"))
        + "\n"
    )
    return model


if __name__ == "__main__":
    import sys

    sys.path.insert(0, "eval")
    from fidelity import clean, heldout, measure

    model = fit()
    _, docs, t, _ = heldout()
    p = model.predict(matrix(list(map(clean, docs)))).clip(0, 1)
    np.save(".cache/combined.npy", p)
    print(measure(t, p))
