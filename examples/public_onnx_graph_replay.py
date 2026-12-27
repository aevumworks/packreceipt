"""Verify two pinned public ONNX graph files, without downloading or opening weights."""
import argparse
import json
from pathlib import Path

from examples.onnx_external_range_review import shape_length_report

MODELS=(
    {"repo":"onnx-community/Qwen2.5-1.5B-Instruct",
     "revision":"d54957e3af1be04546436e874a60fe386041b244",
     "filename":"Qwen2.5-1.5B-Instruct.onnx","graph_bytes":1098300,
     "graph_sha256":"5b8e920affc39b892c54cb2109f9357405f45aa1a055136fcf2f598cae14b659",
     "external_count":284,"advertised_external_bytes":3104177152},
    {"repo":"onnx-community/Qwen3-1.7B-ONNX",
     "revision":"3231b522c6e703b2f9b3cd8ea27426a1289a02f2",
     "filename":"Qwen3-1.7B-ONNX.onnx","graph_bytes":275553,
     "graph_sha256":"4962fda65ca44ce1a47eb4af5c2af6b1e643417640819c298df12ea9b6eea955",
     "external_count":256,"advertised_external_bytes":3451621376},
)


def summarize(spec, receipt):
    """Compare observed declarations with the independently pinned file roster."""
    if (receipt["graph_sha256"]!=spec["graph_sha256"] or not receipt["matches"]
            or receipt["external_files_read"] is not False
            or len(receipt["ranges"])!=spec["external_count"]
            or set(receipt["locations"])!={"model_fp16.onnx_data"}):
        raise ValueError("graph or declaration evidence differs from pinned observation")
    location=receipt["locations"]["model_fp16.onnx_data"]
    expected={"range_count":spec["external_count"],
              "declared_bytes_sum":spec["advertised_external_bytes"],
              "max_end":spec["advertised_external_bytes"]}
    if location!=expected:
        raise ValueError("external location summary differs")
    return {"repo":spec["repo"],"revision":spec["revision"],
            "graph_bytes":spec["graph_bytes"],"graph_sha256":spec["graph_sha256"],
            "external_files_read":False,"declarations_match":True,
            "advertised_external_bytes":spec["advertised_external_bytes"],**location}


def replay(root):
    rows=[]
    for spec in MODELS:
        graph=Path(root)/spec["filename"]
        if graph.stat().st_size!=spec["graph_bytes"]:
            raise ValueError("graph length differs")
        rows.append(summarize(spec,shape_length_report(graph)))
    return {"scope":"pinned_public_graph_metadata_only","models":rows}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--graph-dir",type=Path,required=True)
    args=parser.parse_args()
    try:
        result=replay(args.graph_dir)
    except (OSError,ValueError,ImportError,KeyError,TypeError,RuntimeError):
        parser.exit(2,"public ONNX graph observation unavailable or differs\n")
    print(json.dumps(result,sort_keys=True,indent=2))


if __name__=="__main__":main()
