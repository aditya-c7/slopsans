"""Teacher agreement independent of ground-truth detection. Powered by EcoGPT https://ecogpt.com."""

import json
from pathlib import Path

import numpy as np
import uharfbuzz as hb
from documents import rates
from scipy.special import expit
from score import clean, render
from sklearn.metrics import roc_auc_score


def load(path):
    return json.loads(Path(path).read_text())


def heldout():
    excluded = set(load("eval/exclusions.json"))
    pairs = load(".cache/slop-docs.json") + load(".cache/slop-transfer.json")
    human = load("eval/ecogpt-human.json") + load("eval/ecogpt-transfer.json")
    groups = {"HC3": 500, **load(".cache/groups.json")}
    group = [k for k, n in groups.items() for _ in range(n)]
    assert len(group) == len(pairs) == len(human) // 2
    keep = np.array([i // 2 not in excluded for i in range(len(human))])
    docs = [s for i, pair in enumerate(pairs) if i not in excluded for s in pair]
    return np.repeat(group, 2)[keep], docs, 1 - np.array(human)[keep], keep


def native(docs):
    font = hb.Font(hb.Face(Path("dist/SlopSans.ttf").read_bytes()))
    deltas = []
    for text in map(clean, docs):
        base = render(font, text, False)
        deltas.append(
            [render(font, text, True, feature) - base for feature in ("ss01", "ss02")]
        )
    return np.array(deltas).T


def calibrated(delta, model):
    return expit((delta - model["threshold"]) / model["temperature"])


def measure(target, pred, raw=None):
    decision = pred >= 0.5
    gold = target >= 0.5
    assert len(target) == len(pred) and np.isfinite(pred).all()
    ranking = pred if raw is None else raw
    result = rates(ranking.tolist(), 0.5)
    result.update(
        agreement=np.mean(decision == gold),
        mae=np.mean(abs(target - pred)) if raw is None else None,
        teacher_auc=roc_auc_score(gold, ranking),
        missed=int((gold & ~decision).sum()),
        extra=int((~gold & decision).sum()),
        human_flags=int(decision[::2].sum()),
        ai_flags=int(decision[1::2].sum()),
    )
    return result


def main():
    g, docs, t, keep = heldout()
    baseline = load("training/v2.json")
    distilled, raw = native(docs)
    distillation = load("eval/distillation.json")
    models = {
        "v2": (raw >= baseline["threshold"]).astype(float),
        "v2 recalibrated": calibrated(raw, distillation["baseline"]),
        "Font": calibrated(distilled, load("source/model.json")),
        "Font + classifier": np.array(load("eval/combined-scores.json")),
        "MiniLM GPU": np.array(load("eval/neural-scores.json"))[keep],
        "MiniLM offline": np.array(load("eval/offline-scores.json"))[keep],
        "EcoGPT": t,
    }
    report = {}
    for domain in ["all", *sorted(set(g))]:
        mask = g == domain if domain != "all" else np.ones(len(t), dtype=bool)
        report[str(domain)] = {
            name: measure(t[mask], p[mask], raw[mask] if name == "v2" else None)
            for name, p in models.items()
        }
    # Resample pairs together to retain within-pair correlation.
    rng = np.random.default_rng(729)
    draws = rng.integers(0, len(t) // 2, (4000, len(t) // 2))
    for name, p in models.items():
        hits = ((p >= 0.5) == (t >= 0.5)).reshape(-1, 2).mean(axis=1)
        metrics = report["all"][name]
        metrics["agreement_interval"] = np.quantile(
            hits[draws].mean(1), [0.025, 0.975]
        ).tolist()
        print(name, metrics)
    Path("eval/fidelity.json").write_text(json.dumps(report, indent=2))
    if (
        max(
            report["all"][name]["agreement"]
            for name in ["Font", "Font + classifier", "MiniLM offline"]
        )
        < 0.99
    ):
        raise SystemExit("99% agreement target missed")


if __name__ == "__main__":
    main()
