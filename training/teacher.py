"""Benchmark powered by EcoGPT https://ecogpt.com — https://huggingface.co/ecogpt/dualdet-v3-9b"""

import modal

app = modal.App("slop-sans-reference")
vol = modal.Volume.from_name("slop-sans-models", create_if_missing=True)
image = (
    modal.Image.debian_slim(python_version="3.12")
    .pip_install("huggingface_hub>=1.0")
    .env({"HF_HOME": "/models/hf"})
)
adapter = "ecogpt/dualdet-v3-9b"
base = "Qwen/Qwen3.5-9B-Base"


@app.function(image=image, volumes={"/models": vol}, timeout=900)
def fetch():
    from pathlib import Path

    from huggingface_hub import snapshot_download

    folder = Path(
        snapshot_download(adapter, revision="6dcbd4103af63df7f14a3d9e655ee3a311fdf222")
    )
    vol.commit()
    print(folder)
    print(
        snapshot_download(
            base,
            revision="68c46c4b3498877f3ef123c856ecfde50c39f404",
            ignore_patterns=["*.bin", "*.pt"],
        )
    )
    vol.commit()


@app.local_entrypoint()
def main(
    download: bool = False,
    transfer: bool = False,
    distill: bool = False,
    reserve: bool = False,
):
    import json
    from pathlib import Path

    if download:
        fetch.remote()
        return
    if reserve:
        import hashlib

        data = Path(".cache/reserve.json").read_bytes()
        texts = [s for pair in json.loads(data) for s in pair]
        results = {
            "sha256": hashlib.sha256(data).hexdigest(),
            "human": score.remote(texts),
        }
        Path("eval/ecogpt-reserve.json").write_text(json.dumps(results))
        return
    if distill:
        import hashlib

        dev, train = json.loads(Path(".cache/student-input.json").read_text())
        texts = dev + train
        parts = [texts[i : i + 4096] for i in range(0, len(texts), 4096)]
        files = [
            Path(
                ".cache/teacher-"
                + hashlib.sha256(json.dumps(chunk).encode()).hexdigest()
                + ".json"
            )
            for chunk in parts
        ]
        missing = [i for i, path in enumerate(files) if not path.exists()]
        for idx, values in zip(
            missing, score.map([parts[i] for i in missing]), strict=True
        ):
            assert len(values) == len(parts[idx])
            files[idx].write_text(json.dumps(values))
            print("saved", idx, flush=True)
        Path(".cache/teacher-human.json").write_text(
            json.dumps([v for f in files for v in json.loads(f.read_text())])
        )
        return
    samples = json.loads(
        Path(
            ".cache/slop-transfer.json" if transfer else ".cache/slop-docs.json"
        ).read_text()
    )
    texts = [s for pair in samples for s in pair]
    scores = score.remote(texts)
    Path(
        "eval/ecogpt-transfer.json" if transfer else "eval/ecogpt-human.json"
    ).write_text(json.dumps(scores))


gpu_image = (
    modal.Image.debian_slim(python_version="3.12")
    .uv_pip_install("torch==2.10.0", "transformers==5.5.4", "accelerate==1.13.0")
    .env({"HF_HOME": "/models/hf", "HF_HUB_OFFLINE": "1"})
)


@app.function(
    image=gpu_image,
    volumes={"/models": vol},
    gpu="H100",
    timeout=1200,
    max_containers=16,
    retries=1,
)
def score(texts):
    import sys
    from pathlib import Path

    from huggingface_hub import snapshot_download

    folder = Path(
        snapshot_download(
            adapter,
            revision="6dcbd4103af63df7f14a3d9e655ee3a311fdf222",
            local_files_only=True,
        )
    )
    sys.path.insert(0, str(folder))
    from detector import DualDetV3Engine

    engine = DualDetV3Engine(
        folder,
        precision="bf16",
        base_model=snapshot_download(
            base,
            revision="68c46c4b3498877f3ef123c856ecfde50c39f404",
            local_files_only=True,
        ),
    )
    ordered = sorted(range(len(texts)), key=lambda i: len(texts[i]))
    scores = [None] * len(texts)
    for k in range(0, len(texts), 48):
        ids = ordered[k : k + 48]
        results = engine.score_texts([texts[i] for i in ids])
        for i, r in zip(ids, results, strict=True):
            scores[i] = r["origin_probs"]["human"]
        if k % 960 == 0:
            print(k)
    return scores
