"""Native ONNX/ORT synthetic CPU interface controls. No downloaded weights."""
import hashlib
import json
import tempfile
import subprocess
import sys
from pathlib import Path
import numpy as np
import onnx
import onnxruntime as ort
from onnx import helper,TensorProto,numpy_helper
from examples.onnx_interface_review import observe,review
T=TensorProto
def model(kind):
    xn="features" if kind=="input_name" else "X"
    ydim="other" if kind=="symbol_split" else "renamed" if kind=="symbol_alias" else "batch"
    xdim="renamed" if kind=="symbol_alias" else 1 if kind=="fixed_batch" else "batch"
    outdim=xdim
    zn="renamed_sum" if kind=="output_name" else "sum"
    inp=[helper.make_tensor_value_info(xn,T.FLOAT,[xdim,2]),helper.make_tensor_value_info("Y",T.FLOAT,[ydim if kind!="fixed_batch" else 1,2])]
    weights=numpy_helper.from_array(np.asarray([3.,5.],dtype=np.float32),name="W")
    if kind=="overridable_weight":inp.append(helper.make_tensor_value_info("W",T.FLOAT,[2]))
    nodes=[helper.make_node("Add",[xn,"W"],["XW"]),helper.make_node("Add",["XW","Y"],["sum_raw" if kind=="output_dtype" else zn]),helper.make_node("Sub",["XW","Y"],["delta"])]
    if kind=="output_dtype":nodes.append(helper.make_node("Cast",["sum_raw"],[zn],to=T.DOUBLE))
    outputs=[helper.make_tensor_value_info(zn,T.DOUBLE if kind=="output_dtype" else T.FLOAT,[outdim,2]),helper.make_tensor_value_info("delta",T.FLOAT,[outdim,2])]
    if kind=="output_order":outputs.reverse()
    g=helper.make_graph(nodes,"fixture",inp,outputs,[weights])
    return helper.make_model(g,opset_imports=[helper.make_opsetid("",18)],ir_version=10)
def main():
    assert onnx.__version__=="1.20.0" and ort.__version__=="1.23.2"
    base=model("baseline")
    # Approved independently declared application ABI.
    inputs=[{"name":n,"dtype":"FLOAT","shape":[{"symbol":"batch"},2],"initializer_default":False} for n in ["X","Y"]]
    outputs=[{"name":n,"dtype":"FLOAT","shape":[{"symbol":"batch"},2]} for n in ["sum","delta"]]
    c={"schema":"packreceipt.onnx-interface.v1","symbol_policy":"relation","interface":{"inputs":inputs,"outputs":outputs}}
    x=np.asarray([[1,2],[3,4],[5,6]],dtype=np.float32);y=np.asarray([[9,8],[7,6],[5,4]],dtype=np.float32)
    opts=ort.SessionOptions();opts.log_severity_level=3;opts.intra_op_num_threads=1;opts.inter_op_num_threads=1
    rows=[]; cli={}
    with tempfile.TemporaryDirectory() as d:
        for name in ["baseline","input_name","output_name","output_order","output_dtype","fixed_batch","symbol_alias","symbol_split","overridable_weight"]:
            m=model(name);onnx.checker.check_model(m)
            path=Path(d)/"fixture.onnx";path.write_bytes(m.SerializeToString())
            o=observe(path);r=review(c,o);exact=review({**c,"symbol_policy":"exact"},o)
            if name in ("baseline","output_order","symbol_alias"):
                raw=json.dumps(c).encode();cp=Path(d)/"contract.json";cp.write_bytes(raw)
                pin=hashlib.sha256(raw).hexdigest()
                def run(h):
                    return subprocess.run([sys.executable,"-B","-m","examples.onnx_interface_review",str(path),str(cp),"--require-contract-sha256",h],capture_output=True,text=True)
                result=run(pin);assert result.returncode==int(not r["matches"]) and json.loads(result.stdout)==r;cli[name]=result.returncode
                if name=="baseline":cli["wrong_pin"]=run("0"*64).returncode;assert cli["wrong_pin"]==2
            sess=ort.InferenceSession(path.read_bytes(),sess_options=opts,providers=["CPUExecutionProvider"])
            observed={"input_names":[v.name for v in sess.get_inputs()],"output_names":[v.name for v in sess.get_outputs()],"overridable":[v.name for v in sess.get_overridable_initializers()]}
            try:
                named=sess.run(["sum","delta"],{"X":x,"Y":y});named_success=True;named_values=[v.tolist() for v in named]
            except Exception:named_success=False;named_values=None
            try:
                positional=sess.run(None,{"X":x,"Y":y});pos_success=True;pos_values=[v.tolist() for v in positional];dtypes=[str(v.dtype) for v in positional]
            except Exception:pos_success=False;pos_values=None;dtypes=None
            initializers_equal=m.graph.initializer[0].SerializeToString()==base.graph.initializer[0].SerializeToString()
            rows.append({"case":name,"initializer_bytes_equal":initializers_equal,"interface_relation":r,"interface_exact":exact,
                **observed,"named_success":named_success,"named_values":named_values,"positional_success":pos_success,"positional_values":pos_values,"positional_dtypes":dtypes})
    # Symbolic same-name relation may not be enforced by runtime; broadcast
    # a one-row Y with a three-row X in the original synthetic graph.
    ss=ort.InferenceSession(base.SerializeToString(),sess_options=opts,providers=["CPUExecutionProvider"])
    b=ss.run(["sum"],{"X":x,"Y":y[:1]})[0]
    observed={"onnx":onnx.__version__,"ort":ort.__version__,"cpu":True,"cases":rows,"cli":cli,"same_symbol_broadcast":{"accepted":True,"output_shape":list(b.shape)}}
    print(json.dumps(observed,indent=2,sort_keys=True))
if __name__=="__main__":main()
