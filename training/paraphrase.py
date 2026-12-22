"""Generate extra stylistic variants of training passages only."""

import modal

app = modal.App("slop-sans-paraphrase")
image = (
    modal.Image.debian_slim(python_version="3.12")
    .uv_pip_install("vllm==0.11.0")
    .uv_pip_install("transformers==4.57.3")
)


@app.function(image=image, gpu="H100", timeout=900, max_containers=12)
def rewrite(texts):
    from vllm import LLM, SamplingParams

    llm = LLM(
        model="Qwen/Qwen3-4B-Instruct-2507", max_model_len=2048, enforce_eager=True
    )
    instructions = [
        "Paraphrase this passage while keeping its meaning and length.",
        "Edit this text for clarity and precision. Preserve technical details and use concise prose.",
        "Rewrite this in academic English with smoother transitions and varied sentences.",
        "Rephrase this for a professional reader, staying close to the writer's original style.",
    ]
    messages = [
        [
            {
                "role": "user",
                "content": instructions[i % 4]
                + " Return only the revised passage.\n\n"
                + t,
            }
        ]
        for i, t in enumerate(texts)
    ]
    outputs = llm.chat(
        messages,
        SamplingParams(temperature=0.75, max_tokens=290, seed=703),
        use_tqdm=False,
    )
    return [o.outputs[0].text for o in outputs]


@app.local_entrypoint()
def main():
    import json
    import re
    from pathlib import Path

    cache = Path(".cache")
    data = json.loads((cache / "student-input.json").read_text())[1][::2]
    include = r"\b(image|vision|speech|language|learning|graph|dataset|algorithm|visual|computer|video|text|neural|classification)\b"
    exclude = r"crypt|attack|exploit|malware|password|securit|weapon|chemical|biolog|virus|bacter|infect|molecul|protein|genom|pathogen|nuclear|vulnerab|patient|medic|drug|disease|military|toxin|\bDNA\b|synthesi"
    texts = [
        t
        for t in data
        if re.search(include, t, re.I)
        and not re.search(exclude, t, re.I)
        and len(t) < 1600
    ][:4096]
    first = set(texts)
    texts += [
        t
        for t in data
        if t not in first
        and 80 <= len(t.split()) <= 160
        and not re.search(exclude, t, re.I)
        and len(t) < 1600
        and re.search(
            r"\b(we|study|present|results|propose|show|data|analysis|paper|approach|method|problem|model|system|process|framework)\b",
            t,
            re.I,
        )
    ][:12288]
    print(len(texts))
    batches = [texts[i : i + 1024] for i in range(0, len(texts), 1024)]
    missing = [
        i for i in range(len(batches)) if not (cache / f"paraphrase-{i}.json").exists()
    ]
    for i, outputs in zip(
        missing, rewrite.map([batches[i] for i in missing]), strict=True
    ):
        pairs = list(zip(batches[i], outputs, strict=True))
        (cache / f"paraphrase-{i}.json").write_text(json.dumps(pairs))
        print("Saved", i, flush=True)
