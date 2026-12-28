"""Four pinned public graph headers; no weight file is opened or model run."""
import argparse
import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path
from examples.public_onnx_graph_replay import MODELS
from examples.onnx_external_range_review import graph_bytes
from examples.onnx_interface_review import observe_bytes,review as compare
from examples.onnx_port_budget import calculate

def replay(root):
    summaries=[];interfaces={};cli={}
    for spec in MODELS:
        data=graph_bytes(Path(root)/spec["filename"])
        if len(data)!=spec["graph_bytes"] or hashlib.sha256(data).hexdigest()!=spec["graph_sha256"]:
            raise ValueError("graph pin mismatch")
        o=observe_bytes(data);interfaces[spec["filename"]]=o
        # Explicit declared past ports from the known pinned model family.
        past=[p for p in o["inputs"] if p["name"].startswith("past_key_values.")]
        assert past and all(not p["initializer_default"] for p in past)
        selected=[{"role":"inputs","name":p["name"]} for p in past]
        assumptions={"batch_size":1,"past_sequence_length":4096}
        size=calculate(o,selected,assumptions,2**63-1)
        per=calculate(o,selected,{**assumptions,"past_sequence_length":1},2**63-1)
        assert size["logical_bytes"]==per["logical_bytes"]*4096
        if spec["repo"].endswith("Llama-3.2-1B-Instruct"):
            with tempfile.TemporaryDirectory() as d:
                contract={"schema":"packreceipt.onnx-port-budget.v1","graph_sha256":spec["graph_sha256"],
                          "selected":selected,"symbols":assumptions,"limit_bytes":200*1024**2}
                raw=json.dumps(contract).encode();cp=Path(d)/"budget.json";cp.write_bytes(raw)
                def run(pin):return subprocess.run([sys.executable,"-B","-m","examples.onnx_port_budget",str(Path(root)/spec["filename"]),str(cp),"--require-contract-sha256",pin],capture_output=True,text=True)
                r=run(hashlib.sha256(raw).hexdigest())
                assert r.returncode==int(size["logical_bytes"]>contract["limit_bytes"])
                assert json.loads(r.stdout)["logical_bytes"]==size["logical_bytes"]
                cli[spec["variant"]]=r.returncode
                if spec["variant"]=="fp16":cli["wrong_pin"]=run("0"*64).returncode;assert cli["wrong_pin"]==2
        summaries.append({"repo":spec["repo"],"revision":spec["revision"],"variant":spec["variant"],
                          "graph_sha256":spec["graph_sha256"],"graph_bytes":len(data),
                          "inputs":len(o["inputs"]),"outputs":len(o["outputs"]),
                          "past_ports":len(past),"cache_dtypes":sorted({p["dtype"] for p in past}),
                          "bytes_per_token_batch1":per["logical_bytes"],"batch1_4096_past_logical_bytes":size["logical_bytes"],
                          "first_past_shape":past[0]["shape"],"first_past_dtype":past[0]["dtype"]})
    # Independent arithmetic from the explicitly pinned port dimensions.
    expected=[56*2*128*4,56*8*128*2,32*8*64*2,32*8*64*4]
    assert [x["bytes_per_token_batch1"] for x in summaries]==expected
    assert cli=={"fp16":0,"wrong_pin":2,"q4":1}
    a,b=interfaces["llama-model_fp16.onnx"],interfaces["llama-model_q4.onnx"]
    verdict=compare({"schema":"packreceipt.onnx-interface.v1","symbol_policy":"exact","interface":a},b)
    assert not verdict["matches"] and summaries[3]["batch1_4096_past_logical_bytes"]==2*summaries[2]["batch1_4096_past_logical_bytes"]
    return {"scope":"pinned_public_graph_metadata_only","external_files_read":False,"model_executed":False,
            "runtime_memory_measured":False,"models":summaries,"llama_200_mib_cli":cli,"llama_fp16_vs_q4_exact_interface":verdict}
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--graph-dir",required=True,type=Path);a=p.parse_args();print(json.dumps(replay(a.graph_dir),indent=2,sort_keys=True))
