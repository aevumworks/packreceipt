"""Execute small invented graph controls against actual installed ORT; no public weights."""
import argparse
import json
from pathlib import Path
import tempfile

from examples.onnx_kernel_dtype_review import review


def make_models(root):
    import onnx
    from onnx import helper as h, TensorProto as T
    for dtype in ("FLOAT", "FLOAT16"):
        t = getattr(T, dtype)
        def model(name, node, ins, outs):
            g = h.make_graph([node], name,
                [h.make_tensor_value_info(k, ty, s) for k, ty, s in ins],
                [h.make_tensor_value_info(k, ty, s) for k, ty, s in outs])
            m = h.make_model(g, opset_imports=[h.make_opsetid("", 14),
                h.make_opsetid("com.microsoft", 1)], ir_version=8)
            onnx.save(m, root / f"{name}-{dtype}.onnx")
        model("skipnorm", h.make_node("SkipSimplifiedLayerNormalization",
            ["x", "skip", "gamma"], ["y"], domain="com.microsoft", epsilon=1e-5),
            [("x", t, [1, 2, 4]), ("skip", t, [1, 2, 4]), ("gamma", t, [4])],
            [("y", t, [1, 2, 4])])
        model("gqa", h.make_node("GroupQueryAttention",
            ["q", "k", "v", "", "", "seq", "total"], ["y", "present_k", "present_v"],
            domain="com.microsoft", num_heads=2, kv_num_heads=1, do_rotary=0),
            [("q", t, [1, 2, 64]), ("k", t, [1, 2, 32]), ("v", t, [1, 2, 32]),
             ("seq", T.INT32, [1]), ("total", T.INT32, [1])],
            [("y", t, [1, 2, 64]), ("present_k", t, [1, 1, 2, 32]), ("present_v", t, [1, 1, 2, 32])])
    g = h.make_graph([h.make_node("Constant", [], ["y"], value=h.make_tensor(
        "v", T.FLOAT, [1], [7.0]))], "constant-control", [], [h.make_tensor_value_info("y", T.FLOAT, [1])])
    onnx.save(h.make_model(g, opset_imports=[h.make_opsetid("", 14)], ir_version=8),
              root / "constant.onnx")


def run_models(root):
    import numpy as np
    import onnxruntime as ort
    from onnxruntime.capi import _pybind_state as C
    kernels = C.get_all_opkernel_def()
    rows = []
    with tempfile.TemporaryDirectory() as tmp:
        for path in sorted(root.glob("*-FLOAT*.onnx")):
            name = path.stem
            half = name.endswith("FLOAT16")
            dtype = np.float16 if half else np.float32
            expected_dtype = "float16" if half else "float"
            if name.startswith("skipnorm"):
                op = "SkipSimplifiedLayerNormalization"
                values = np.arange(8, dtype=np.float32).reshape(1, 2, 4) / 4
                feed = {"x": values.astype(dtype), "skip": np.ones((1, 2, 4), dtype=dtype),
                        "gamma": np.ones(4, dtype=dtype)}
                a = values + 1
                expected = a / np.sqrt(np.mean(a*a, axis=-1, keepdims=True) + 1e-5)
                type_key = "T"
            elif name.startswith("gqa"):
                op = "GroupQueryAttention"
                feed = {"q": np.zeros((1, 2, 64), dtype=dtype),
                        "k": np.zeros((1, 2, 32), dtype=dtype),
                        "v": np.concatenate([np.full((1, 1, 32), 2), np.full((1, 1, 32), 4)], axis=1).astype(dtype),
                        "seq": np.array([1], np.int32), "total": np.array([2], np.int32)}
                expected = np.concatenate([np.full((1, 1, 64), 2), np.full((1, 1, 64), 3)], axis=1)
                type_key = "T"
            else:
                raise ValueError("unexpected model")
            direct = any(k.provider == "CPUExecutionProvider" and k.op_name == op
                         and k.domain == "com.microsoft" and
                         f"tensor({expected_dtype})" in k.type_constraints.get(type_key, [])
                         for k in kernels)
            for mode in ("ORT_DISABLE_ALL", "ORT_ENABLE_ALL"):
                opts = ort.SessionOptions()
                opts.graph_optimization_level = getattr(ort.GraphOptimizationLevel, mode)
                opts.intra_op_num_threads = opts.inter_op_num_threads = 1
                opts.enable_profiling = True
                opts.profile_file_prefix = str(Path(tmp) / f"{name}-{mode}")
                session = ort.InferenceSession(str(path), sess_options=opts, providers=["CPUExecutionProvider"])
                y = session.run(None, feed)[0]
                profile = json.loads(Path(session.end_profiling()).read_text())
                verdict = review(profile, operator=op, dtype=expected_dtype, count=1)
                cast_count = sum(e.get("cat") == "Node" and e.get("name", "").endswith("_kernel_time")
                    and e.get("args", {}).get("op_name") == "Cast" for e in profile)
                error = float(np.max(np.abs(y.astype(np.float32) - expected)))
                rows.append({"model": name, "mode": mode, "declared_dtype": expected_dtype,
                    "direct_registered": direct, "output_dtype_correct": y.dtype == dtype,
                    "output_shape_correct": list(y.shape) == list(expected.shape),
                    "numeric_oracle_pass": error <= (0.001 if half else 1e-6),
                    "cast_count": cast_count, "kernel_receipt": verdict})
        control = ort.InferenceSession(str(root / "constant.onnx"), providers=["CPUExecutionProvider"])
        constant_pass = control.run(None, {})[0].tolist() == [7.0]
    return {"runtime": ort.__version__, "rows": rows,
            "constant_control": {"direct_registered": any(k.op_name == "Constant" and k.provider == "CPUExecutionProvider" for k in kernels),
                                 "executed_correctly": constant_pass}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["make", "run"])
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    if args.mode == "make":
        args.directory.mkdir(parents=True, exist_ok=True)
        make_models(args.directory)
    else:
        result = run_models(args.directory)
        print(json.dumps(result, indent=2))
        assert len(result["rows"]) == 8 and all(r["numeric_oracle_pass"] and r["output_dtype_correct"]
            and r["output_shape_correct"] for r in result["rows"])


if __name__ == "__main__":
    main()
