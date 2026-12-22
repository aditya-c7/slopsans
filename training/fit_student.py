"""Fit to soft EcoGPT probabilities and select by agreement on validation data only."""

import json
from pathlib import Path

import numpy as np
from scipy.optimize import minimize
from scipy.sparse import load_npz
from scipy.special import expit, logit
from sklearn.linear_model import SGDRegressor
from sklearn.metrics import roc_auc_score
from sklearn.preprocessing import normalize

cache = Path(".cache")


def calibrate(raw, target):
    # Affine scaling folds into a single cutoff and a score temperature.
    scale = np.std(raw)
    x = raw / scale

    def objective(ab):
        z = ab[0] * x + ab[1]
        diff = expit(z) - target
        return np.mean(np.logaddexp(0, z) - target * z), np.array(
            [(diff * x).mean(), diff.mean()]
        )

    a, b = minimize(objective, [1.0, 0.0], jac=True, method="BFGS").x
    return round(-b * scale / a), round(scale / a, 4)


def evaluate(raw, target, truth):
    threshold, temp = calibrate(raw, target)
    probs = expit((raw - threshold) / temp)
    decision = probs >= 0.5
    return {
        "agreement": float(np.mean(decision == (target >= 0.5))),
        "mae": float(np.mean(abs(probs - target))),
        "teacher_auc": roc_auc_score(target >= 0.5, probs),
        "origin_auc": roc_auc_score(truth, raw),
        "threshold": threshold,
        "temperature": temp,
    }


def train():
    vocab = np.array(json.loads((cache / "vocab.json").read_text()))
    dev = load_npz(cache / "validation.npz")
    x = load_npz(cache / "distill.npz")
    human = np.asarray(json.loads((cache / "teacher-human.json").read_text()))
    assert len(human) == x.shape[0] + dev.shape[0]
    assert np.isfinite(human).all() and human.min() >= 0 and human.max() <= 1
    n = dev.shape[0]
    target = 1 - human[:n]
    ai = 1 - human[n:]
    truth = np.arange(n) % 2
    old = json.loads(Path("training/v2.json").read_text())
    # Recompute using the exact original vocabulary, including rare terms.
    from distill import encode, inputs
    from sklearn.feature_extraction.text import CountVectorizer

    v = CountVectorizer(
        analyzer="char",
        lowercase=False,
        ngram_range=(1, 6),
        vocabulary=list(old["weights"]),
    )
    old_raw = v.transform(map(encode, inputs()[0])) @ np.array(
        list(old["weights"].values())
    )
    baseline = evaluate(old_raw, target, truth)
    print("V2 calibrated", baseline, flush=True)
    results = {"baseline": baseline}
    best = -np.inf
    normalize(x, copy=False)
    for name, y in [
        ("logits", logit(np.clip(ai, 0.001, 0.999)) / 6.9),
        ("soft", 2 * ai - 1),
    ]:
        estimator = SGDRegressor(
            alpha=1e-6,
            fit_intercept=False,
            learning_rate="constant",
            eta0=0.18,
            random_state=78,
            average=True,
            max_iter=10,
            tol=None,
        )
        estimator.fit(x, y)
        for budget in (14000, 30000):
            selected = np.argsort(-abs(estimator.coef_))[:budget]
            reduced = normalize(x[:, selected], copy=False)
            reg = SGDRegressor(
                alpha=1e-6,
                fit_intercept=False,
                learning_rate="constant",
                eta0=0.16,
                random_state=78,
                average=True,
                max_iter=10,
                tol=None,
            )
            reg.fit(reduced, y)
            w = np.rint(reg.coef_ * (440 / np.max(abs(reg.coef_)))).astype(int)
            raw = dev[:, selected] @ w
            stats = evaluate(raw, target, truth)
            key = f"{name}-{budget}"
            results[key] = stats
            print(key, stats, flush=True)
            # Give agreement priority while penalizing poorly calibrated scores.
            merit = stats["agreement"] - 0.3 * stats["mae"]
            if merit > best:
                best = merit
                results["selected"] = key
                model = {
                    "threshold": stats["threshold"],
                    "temperature": stats["temperature"],
                    "weights": {
                        str(vocab[i]): int(c) for i, c in zip(selected, w) if c
                    },
                }
                (cache / "student.json").write_text(json.dumps(model, sort_keys=True))
            (cache / "validation.json").write_text(json.dumps(results, indent=2))


if __name__ == "__main__":
    train()
