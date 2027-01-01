"""Native IPython controls for the explicit JSON-result binding; invented code only."""
import json
from decimal import Decimal
import IPython
from IPython.core.interactiveshell import InteractiveShell
from IPython.utils.capture import capture_output
from examples.research_delivery_gate import parse,review_result_binding

def main():
    rows=[]
    for label,raw,wrong in [
      ("large_integer",'{"score":9007199254740993}','{"score":9007199254740992}'),
      ("decimal",'{"score":0.10000000000000001}','{"score":0.1}'),
      ("boolean",'{"score":true}','{"score":1}'),
      ("string",'{"score":"6"}','{"score":6}'),
    ]:
        shell=InteractiveShell()
        with capture_output() as capture:
            run=shell.run_cell("print("+repr(raw)+")")
        assert run.success and capture.stdout.strip()==raw
        cell={"cell_type":"code","id":"result","outputs":[{"output_type":"stream","name":"stdout","text":capture.stdout}]}
        nb={"nbformat":4,"cells":[cell]}
        for mode,value in [("match",raw),("changed",wrong),("extra",raw[:-1]+',"extra":0}')]:
            result=review_result_binding(nb,parse(value.encode(),exact=True),{"cell_id":"result"})
            assert result["matches"]==(mode=="match")
            rows.append({"type":label,"case":mode,"status":result["status"]})
    print(json.dumps({"ipython":IPython.__version__,"rows":rows},indent=2))
if __name__=="__main__":main()
