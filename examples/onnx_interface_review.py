"""Metadata-only input/output contract for a bounded trusted ONNX graph."""
import argparse
import hashlib
import json
from pathlib import Path
from examples.onnx_external_range_review import graph_bytes, MAX_GRAPH

MAX_PORTS=4096
def observe(path):
    return observe_bytes(graph_bytes(Path(path)))

def observe_bytes(data):
    import onnx
    if type(data) is not bytes or not data or len(data)>MAX_GRAPH:raise ValueError("graph byte budget")
    try:model=onnx.load_model_from_string(data)
    except Exception as exc:raise ValueError("invalid ONNX graph") from exc
    graph=model.graph
    defaults={t.name for t in graph.initializer}
    if graph.sparse_initializer or len(defaults)!=len(graph.initializer):
        raise ValueError("unsupported/ambiguous initializer declarations")
    def ports(group,is_input):
        result=[]
        for item in group:
            if not item.type.HasField("tensor_type"):raise ValueError("non-tensor port")
            tt=item.type.tensor_type
            if not tt.elem_type:raise ValueError("undefined dtype")
            shape=None
            if tt.HasField("shape"):
                shape=[]
                for d in tt.shape.dim:
                    which=d.WhichOneof("value")
                    shape.append(d.dim_value if which=="dim_value" else {"symbol":d.dim_param} if which=="dim_param" else None)
            row={"name":item.name,"dtype":onnx.TensorProto.DataType.Name(tt.elem_type),"shape":shape}
            if is_input:row["initializer_default"]=item.name in defaults
            result.append(row)
        return result
    return {"inputs":ports(graph.input,True),"outputs":ports(graph.output,False)}

def normalized(interface,policy):
    if type(interface) is not dict or set(interface)!={"inputs","outputs"}:raise ValueError("port interface")
    symbols={};result={}
    for group in ("inputs","outputs"):
        if type(interface[group]) is not list or len(interface[group])>MAX_PORTS:raise ValueError("port count")
        names=set();rows=[]
        for row in interface[group]:
            keys={"name","dtype","shape"}|({"initializer_default"} if group=="inputs" else set())
            if type(row) is not dict or set(row)!=keys or type(row["name"]) is not str or not 1<=len(row["name"])<=1024 or row["name"] in names or type(row["dtype"]) is not str or not row["dtype"]:
                raise ValueError("port identity")
            if group=="inputs" and type(row["initializer_default"]) is not bool:raise ValueError("default declaration")
            names.add(row["name"]);shape=row["shape"]
            if shape is not None and (type(shape) is not list or len(shape)>128):raise ValueError("shape")
            dims=None if shape is None else []
            for d in shape or []:
                if d is None:dims.append(None)
                elif type(d) is int and 0<=d<2**63:dims.append(d)
                elif type(d) is dict and set(d)=={"symbol"} and type(d["symbol"]) is str and 1<=len(d["symbol"])<=1024:
                    s=d["symbol"];symbols.setdefault(s,len(symbols));dims.append({"symbol":symbols[s] if policy=="relation" else s})
                else:raise ValueError("dimension")
            rows.append({**row,"shape":dims})
        result[group]=rows
    return result

def review(contract,observed):
    if type(contract) is not dict or set(contract)!={"schema","symbol_policy","interface"} or contract["schema"]!="packreceipt.onnx-interface.v1" or contract["symbol_policy"] not in ("exact","relation"):
        raise ValueError("contract")
    policy=contract["symbol_policy"]
    a,b=normalized(contract["interface"],policy),normalized(observed,policy)
    return {"matches":a==b,"symbol_policy":policy,"inputs_match":a["inputs"]==b["inputs"],"outputs_match":a["outputs"]==b["outputs"]}

def unique(pairs):
    r={}
    for k,v in pairs:
        if k in r:raise ValueError("duplicate key")
        r[k]=v
    return r
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("model",type=Path);p.add_argument("contract",type=Path);p.add_argument("--require-contract-sha256",required=True);a=p.parse_args()
    try:
        with a.contract.open("rb") as f:raw=f.read(1024*1024+1)
        if len(raw)>1024*1024 or hashlib.sha256(raw).hexdigest()!=a.require_contract_sha256:raise ValueError("contract pin")
        c=json.loads(raw,object_pairs_hook=unique);r=review(c,observe(a.model))
    except (ValueError,TypeError,OSError,ImportError,UnicodeError,RecursionError,RuntimeError):p.exit(2,"ONNX interface evidence unavailable\n")
    print(json.dumps(r,sort_keys=True));return int(not r["matches"])
if __name__=="__main__":raise SystemExit(main())
