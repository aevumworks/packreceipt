"""Actual ORT CPU two-step recurrence with four invented cache tensors."""
import hashlib
import json
from pathlib import Path
import tempfile
import subprocess
import sys
from examples.onnx_cache_route_review import review


def replay():
    import onnx
    from onnx import TensorProto as T, helper as h
    import onnxruntime as ort
    import numpy as np
    names = [f"{layer}.{role}" for layer in (0, 1) for role in ("key", "value")]
    inputs = ["past_key_values." + n for n in names]
    outputs = ["present." + n for n in names]
    nodes = [h.make_node("Concat", [inp, f"marker_{i}"], [out], axis=2)
             for i, (inp, out) in enumerate(zip(inputs, outputs))]
    graph = h.make_graph(nodes, "invented_cache_route",
        [h.make_tensor_value_info(n, T.FLOAT, [1, 1, "past", 1]) for n in inputs],
        [h.make_tensor_value_info(n, T.FLOAT, [1, 1, "present", 1]) for n in outputs],
        initializer=[h.make_tensor(f"marker_{i}", T.FLOAT, [1, 1, 1, 1], [10*(i+1)])
                     for i in range(4)])
    raw = h.make_model(graph, opset_imports=[h.make_opsetid("", 14)], ir_version=8).SerializeToString()
    graph_sha = hashlib.sha256(raw).hexdigest()
    so = ort.SessionOptions()
    so.intra_op_num_threads = so.inter_op_num_threads = 1
    sess = ort.InferenceSession(raw, sess_options=so, providers=["CPUExecutionProvider"])
    def doc(mapping):
        return {"schema": "packreceipt.onnx-cache-route.v1", "graph_sha256": graph_sha,
                "routes": [{"input": n, "previous_output": x} for n, x in zip(inputs, mapping)]}
    approved = doc(outputs)
    cases = [
        ("by_name", outputs, outputs),
        ("reverse_enumeration_by_name", outputs[::-1], outputs),
        ("reverse_enumeration_by_position", outputs[::-1], outputs[::-1]),
        ("swap_key_value", outputs, [outputs[1], outputs[0], outputs[2], outputs[3]]),
        ("swap_layers", outputs, outputs[2:]+outputs[:2]),
        ("duplicate_source", outputs, [outputs[0], outputs[0], outputs[2], outputs[3]]),
    ]
    rows = []
    for name, requested, routes in cases:
        first = sess.run(requested, {n: np.full((1,1,1,1), i+1, np.float32) for i,n in enumerate(inputs)})
        by_name = dict(zip(requested, first))
        next_feeds = {n: by_name[src] for n,src in zip(inputs, routes)}
        second = sess.run(outputs, next_feeds)
        wrong = []
        for i, x in enumerate(second):
            # Independent oracle, not a second routing implementation.
            expected = [i+1, 10*(i+1), 10*(i+1)]
            if x.reshape(-1).tolist() != expected:
                wrong.append(outputs[i])
            assert x.shape == (1, 1, 3, 1) and x.dtype == np.float32
        result = review(approved, doc(routes))
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            graph_file = root / "graph.onnx"; graph_file.write_bytes(raw)
            approved_file = root / "approved.json"; approved_file.write_text(json.dumps(approved))
            observed_file = root / "observed.json"; observed_file.write_text(json.dumps(doc(routes)))
            cp = subprocess.run([sys.executable,"-S","-B","-m","examples.onnx_cache_route_review",str(approved_file),str(observed_file),"--graph",str(graph_file),"--require-approved-sha256",hashlib.sha256(approved_file.read_bytes()).hexdigest()],capture_output=True,text=True)
            assert cp.returncode == int(bool(wrong)) and json.loads(cp.stdout) == result
        assert result["matched"] == (not wrong)
        rows.append({"case":name, "output_shapes":[list(x.shape) for x in second],
                     "output_logical_bytes":sum(x.nbytes for x in second),
                     "wrong_slots":wrong, "cli_exit":cp.returncode, "route_receipt":result})
    assert [len(r["wrong_slots"]) for r in rows] == [0,0,4,2,4,1]
    return {"graph_sha256":graph_sha,"runtime":ort.__version__,
            "scope":"invented CPU recurrence; no real model or memory measurement","cases":rows}


if __name__ == "__main__":
    print(json.dumps(replay(), indent=2))
