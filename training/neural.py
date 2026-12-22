"""Larger offline student benchmark. Distilled from DualDet-v3-9B by EcoGPT https://ecogpt.com."""

import json
from pathlib import Path

import modal

app = modal.App("slop-sans-neural")
image = (
    modal.Image.debian_slim(python_version="3.12")
    .uv_pip_install("torch==2.10.0", "transformers==5.5.4", "accelerate==1.13.0")
    .env({"HF_HOME": "/models/hf", "HF_HUB_OFFLINE": "1"})
)
volume = modal.Volume.from_name("slop-sans-models")
backbone = "sentence-transformers/all-MiniLM-L6-v2"
revision = "1110a243fdf4706b3f48f1d95db1a4f5529b4d41"


@app.function(image=image, volumes={"/models": volume}, timeout=500)
def prepare(data):
    import os

    os.environ["HF_HUB_OFFLINE"] = "0"
    from huggingface_hub import snapshot_download

    p = snapshot_download(
        backbone,
        revision=revision,
        allow_patterns=[
            "config.json",
            "model.safetensors",
            "tokenizer.json",
            "tokenizer_config.json",
            "special_tokens_map.json",
            "vocab.txt",
        ],
    )
    import torch
    from transformers import AutoTokenizer

    tok = AutoTokenizer.from_pretrained(p)
    ids = tok(data, truncation=True, max_length=320, padding=False)["input_ids"]
    inputs = torch.zeros(len(ids), 320, dtype=torch.int32)
    for i, row in enumerate(ids):
        inputs[i, : len(row)] = torch.tensor(row)
    torch.save(inputs, "/models/inputs.pt")
    volume.commit()
    print(inputs.shape, flush=True)


@app.function(image=image, volumes={"/models": volume}, gpu="H100", timeout=1400)
def train(n, labels):
    import torch
    from huggingface_hub import snapshot_download
    from transformers import AutoModelForSequenceClassification

    torch.manual_seed(704)
    path = snapshot_download(
        backbone,
        revision=revision,
        local_files_only=True,
        allow_patterns=[
            "config.json",
            "model.safetensors",
            "tokenizer.json",
            "tokenizer_config.json",
            "special_tokens_map.json",
            "vocab.txt",
        ],
    )
    model = AutoModelForSequenceClassification.from_pretrained(
        path, num_labels=1
    ).cuda()
    tokens = torch.load("/models/inputs.pt", map_location="cuda", weights_only=True)
    labels = 1 - torch.tensor(labels, device="cuda")
    assert len(labels) == len(tokens)
    counts = (tokens != 0).sum(1)
    optimizer = torch.optim.AdamW(
        model.parameters(), lr=3e-5, weight_decay=0.01, fused=True
    )
    batch = 96
    steps = 3 * ((len(labels) - n + batch - 1) // batch)
    sched = torch.optim.lr_scheduler.OneCycleLR(
        optimizer, 4e-5, total_steps=steps, pct_start=0.08
    )

    def forward(idx):
        ids = tokens[idx, : int(counts[idx].max())]
        with torch.autocast("cuda", dtype=torch.bfloat16):
            return (
                model(input_ids=ids, attention_mask=ids.ne(0).long())
                .logits.float()
                .flatten()
            )

    best = 0
    for epoch in range(3):
        model.train()
        ids = torch.arange(n, len(tokens), device="cuda")
        order = ids[(counts[ids] + torch.rand(len(ids), device="cuda") * 32).argsort()]
        batches = order.split(batch)
        for step, i in enumerate(torch.randperm(len(batches)).tolist()):
            idx = batches[i]
            optimizer.zero_grad(set_to_none=True)
            z = forward(idx)
            loss = torch.nn.functional.binary_cross_entropy_with_logits(z, labels[idx])
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            optimizer.step()
            sched.step()
            if step % 300 == 0:
                print(epoch, step, loss.item(), flush=True)
        model.eval()
        with torch.inference_mode():
            pred = torch.cat(
                [forward(b) for b in torch.arange(n, device="cuda").split(batch)]
            ).sigmoid()
        agreement = ((pred >= 0.5) == (labels[:n] >= 0.5)).float().mean().item()
        mae = (pred - labels[:n]).abs().mean().item()
        print("epoch", epoch, "agreement", agreement, "mae", mae, flush=True)
        if agreement - 0.3 * mae > best:
            best = agreement - 0.3 * mae
            model.save_pretrained("/models/student")
            volume.commit()
    return best


@app.function(image=image, volumes={"/models": volume}, gpu="H100", timeout=300)
def evaluate(data):
    import torch
    from huggingface_hub import snapshot_download
    from transformers import AutoModelForSequenceClassification, AutoTokenizer

    p = snapshot_download(
        backbone,
        revision=revision,
        local_files_only=True,
        allow_patterns=[
            "config.json",
            "model.safetensors",
            "tokenizer.json",
            "tokenizer_config.json",
            "special_tokens_map.json",
            "vocab.txt",
        ],
    )
    tok = AutoTokenizer.from_pretrained(p)
    model = (
        AutoModelForSequenceClassification.from_pretrained(
            "/models/student", dtype=torch.float32
        )
        .cuda()
        .eval()
    )
    pred = []
    with torch.inference_mode():
        for i in range(0, len(data), 96):
            x = tok(
                data[i : i + 96],
                truncation=True,
                max_length=320,
                padding=True,
                return_tensors="pt",
            ).to("cuda")
            pred.extend(model(**x).logits.flatten().sigmoid().tolist())
    return pred


@app.local_entrypoint()
def main(stage: str):
    if stage == "evaluate":
        texts = [
            t
            for suffix in ("docs", "transfer")
            for pair in json.loads(Path(f".cache/slop-{suffix}.json").read_text())
            for t in pair
        ]
        Path("eval/neural-scores.json").write_text(json.dumps(evaluate.remote(texts)))
        return
    dev, data = json.loads(Path(".cache/student-input.json").read_text())
    if stage == "prepare":
        prepare.remote(dev + data)
    elif stage == "train":
        train.remote(
            len(dev), json.loads(Path(".cache/teacher-human.json").read_text())
        )
