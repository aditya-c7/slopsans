"""Bundle the optional English student and runtime for offline file:// use."""

import base64
import json
from pathlib import Path

from huggingface_hub import hf_hub_download


def bundle(output):
    web = Path(".cache/web/node_modules/onnxruntime-web/dist")
    vocab = Path(
        hf_hub_download(
            "sentence-transformers/all-MiniLM-L6-v2",
            "vocab.txt",
            revision="1110a243fdf4706b3f48f1d95db1a4f5529b4d41",
        )
    )
    with Path(output).open("w") as f:
        f.write(
            "// Distilled from DualDet-v3-9B by EcoGPT https://ecogpt.com. See EcoGPT-LICENSE.txt and ThirdPartyNotices.txt.\n"
        )
        f.write("(function(){\n")
        f.write((web / "ort.wasm.min.js").read_text())
        f.write(
            "\nconst vocabulary=" + json.dumps(vocab.read_text().splitlines()) + ";\n"
        )
        f.writelines(
            f'const {name}="' + base64.b64encode(path.read_bytes()).decode() + '";\n'
            for name, path in [
                ("wasm", web / "ort-wasm-simd.wasm"),
                ("network", Path(".cache/student.onnx")),
            ]
        )
        f.write(Path("training/neural-browser.js").read_text())
        f.write("\n})();\n")


if __name__ == "__main__":
    bundle("dist/neural.js")
