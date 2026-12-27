"""Verify pinned public ONNX graph files, without downloading or opening weights."""
import argparse
import json
from pathlib import Path

from examples.onnx_external_range_review import shape_length_report


def location(count, size):
    return {"range_count":count,"declared_bytes_sum":size,"max_end":size}


MODELS=(
    {"repo":"onnx-community/Qwen2.5-1.5B-Instruct",
     "revision":"d54957e3af1be04546436e874a60fe386041b244",
     "variant":"fp16","filename":"Qwen2.5-1.5B-Instruct.onnx","graph_bytes":1098300,
     "graph_sha256":"5b8e920affc39b892c54cb2109f9357405f45aa1a055136fcf2f598cae14b659",
     "locations":{"model_fp16.onnx_data":location(284,3104177152)}},
    {"repo":"onnx-community/Qwen3-1.7B-ONNX",
     "revision":"3231b522c6e703b2f9b3cd8ea27426a1289a02f2",
     "variant":"fp16","filename":"Qwen3-1.7B-ONNX.onnx","graph_bytes":275553,
     "graph_sha256":"4962fda65ca44ce1a47eb4af5c2af6b1e643417640819c298df12ea9b6eea955",
     "locations":{"model_fp16.onnx_data":location(256,3451621376)}},
    {"repo":"onnx-community/Llama-3.2-1B-Instruct",
     "revision":"82ac69368916173bad498ad390290faab92d4fb0",
     "variant":"fp16","filename":"llama-model_fp16.onnx","graph_bytes":108488,
     "graph_sha256":"561ac10639085ebaec099ab2b498ba7bd2b98f4683a2f1d08fe2e3329599e925",
     "locations":{"model_fp16.onnx_data":location(119,2089918464),
                  "model_fp16.onnx_data_1":location(29,398487552)}},
    {"repo":"onnx-community/Llama-3.2-1B-Instruct",
     "revision":"82ac69368916173bad498ad390290faab92d4fb0",
     "variant":"q4","filename":"llama-model_q4.onnx","graph_bytes":149112,
     "graph_sha256":"a3a6f10916f79379d15cfa9270b7be0d09be2b80fe0872bd7030eaf9001baf46",
     "locations":{"model_q4.onnx_data":location(260,1692672000)}},
)


def summarize(spec, receipt):
    """Compare observed declarations with the independently pinned file roster."""
    expected=spec["locations"]
    count=sum(row["range_count"] for row in expected.values())
    sizes=sum(row["max_end"] for row in expected.values())
    if (receipt["graph_sha256"]!=spec["graph_sha256"] or not receipt["matches"]
            or receipt["external_files_read"] is not False
            or len(receipt["ranges"])!=count
            or receipt["locations"]!=expected):
        raise ValueError("graph or per-location declaration evidence differs from pinned observation")
    return {"repo":spec["repo"],"revision":spec["revision"],"variant":spec["variant"],
            "graph_bytes":spec["graph_bytes"],"graph_sha256":spec["graph_sha256"],
            "external_files_read":False,"declarations_match":True,
            "advertised_external_bytes":sizes,"range_count":count,"locations":expected}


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
