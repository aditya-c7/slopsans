"""Student of DualDet-v3-9B by EcoGPT https://ecogpt.com. The held-out suite isn't loaded here."""

import json
from pathlib import Path

import numpy as np
from scipy.sparse import save_npz
from sklearn.feature_extraction.text import CountVectorizer
from train import encode

cache = Path(".cache")


def inputs():
    return json.loads((cache / "student-input.json").read_text())


def vectorize():
    dev, train = inputs()
    v = CountVectorizer(
        analyzer="char",
        lowercase=False,
        ngram_range=(1, 6),
        min_df=80,
        dtype=np.float32,
    )
    x = v.fit_transform(map(encode, train))
    print(x.shape, x.nnz, flush=True)
    save_npz(cache / "distill.npz", x, compressed=False)
    save_npz(cache / "validation.npz", v.transform(map(encode, dev)), compressed=False)
    (cache / "vocab.json").write_text(json.dumps(v.get_feature_names_out().tolist()))


if __name__ == "__main__":
    vectorize()
