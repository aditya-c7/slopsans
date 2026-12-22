"""Export a single unpadded MiniLM sequence. Row-wise int8 weights, FP32 arithmetic."""

from pathlib import Path

import numpy as np
from onnx import TensorProto as T
from onnx import checker, numpy_helper, save
from onnx import helper as h
from safetensors.numpy import load_file


def export(path):
    weights = {
        k.replace(".gamma", ".weight").replace(".beta", ".bias"): v
        for k, v in load_file(path).items()
    }
    nodes = []
    tensors = []

    def const(a):
        name = "t" + str(len(tensors))
        tensors.append(numpy_helper.from_array(np.asarray(a), name))
        return name

    def op(name, *inputs, **opts):
        out = "v" + str(len(nodes))
        nodes.append(h.make_node(name, inputs, [out], **opts))
        return out

    def quantized(a):
        scale = np.maximum(abs(a).max(axis=1) / 127, 1e-9).astype("float32")
        q = np.rint(a / scale[:, None]).astype("int8")
        return op("DequantizeLinear", const(q), const(scale), axis=0)

    def linear(x, key):
        a = weights[key + ".weight"]
        w = quantized(a) if len(a) > 1 else const(a)
        return op("Gemm", x, w, const(weights[key + ".bias"]), transB=1)

    def norm(x, key):
        return op(
            "LayerNormalization",
            x,
            const(weights[key + ".weight"]),
            const(weights[key + ".bias"]),
            epsilon=1e-12,
        )

    length = op("Gather", op("Shape", "ids"), const(np.int64(0)))
    positions = op("Range", const(np.int64(0)), length, const(np.int64(1)))
    key = "bert.embeddings."
    words = op("Gather", quantized(weights[key + "word_embeddings.weight"]), "ids")
    pos = op("Gather", const(weights[key + "position_embeddings.weight"]), positions)
    x = norm(
        op(
            "Add",
            op("Add", words, pos),
            const(weights[key + "token_type_embeddings.weight"][0]),
        ),
        key + "LayerNorm",
    )
    for i in range(6):
        key = f"bert.encoder.layer.{i}."

        def heads(name, perm, key=key, x=x):
            projected = linear(x, key + "attention.self." + name)
            return op(
                "Transpose", op("Reshape", projected, const([-1, 12, 32])), perm=perm
            )

        q, k, v = (
            heads("query", [1, 0, 2]),
            heads("key", [1, 2, 0]),
            heads("value", [1, 0, 2]),
        )
        logits = op("Mul", op("MatMul", q, k), const(np.float32(32**-0.5)))
        attention = op("MatMul", op("Softmax", logits, axis=-1), v)
        merged = op(
            "Reshape", op("Transpose", attention, perm=[1, 0, 2]), const([-1, 384])
        )
        x = norm(
            op("Add", x, linear(merged, key + "attention.output.dense")),
            key + "attention.output.LayerNorm",
        )
        z = linear(x, key + "intermediate.dense")
        cdf = op(
            "Add",
            op("Erf", op("Mul", z, const(np.float32(2**-0.5)))),
            const(np.float32(1)),
        )
        gelu = op("Mul", op("Mul", z, cdf), const(np.float32(0.5)))
        x = norm(
            op("Add", x, linear(gelu, key + "output.dense")), key + "output.LayerNorm"
        )
    pooled = op("Tanh", linear(op("Gather", x, const([0])), "bert.pooler.dense"))
    result = op("Sigmoid", linear(pooled, "classifier"))
    graph = h.make_graph(
        nodes,
        "SlopSansMiniLM",
        [h.make_tensor_value_info("ids", T.INT64, ["sequence"])],
        [h.make_tensor_value_info(result, T.FLOAT, [1, 1])],
        tensors,
    )
    model = h.make_model(graph, opset_imports=[h.make_opsetid("", 17)], ir_version=9)
    checker.check_model(model)
    save(model, ".cache/student.onnx")


if __name__ == "__main__":
    export(Path(".cache/neural/model.safetensors"))
