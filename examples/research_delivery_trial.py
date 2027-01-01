"""Actual subprocess controls for the three-project lab delivery gate."""
import argparse,copy,hashlib,json,random,subprocess,sys,tempfile
from pathlib import Path
from packreceipt.core import scan
from examples.research_delivery_gate import pinned_module,CUE_SHA,RANK_SHA,CUE_SOURCE,RANK_SOURCE

def dump(p,x):p.write_text(json.dumps(x,sort_keys=True),encoding="utf-8")
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cue-source",type=Path,default=CUE_SOURCE);p.add_argument("--rank-source",type=Path,default=RANK_SOURCE);a=p.parse_args()
    cue=pinned_module(a.cue_source,CUE_SHA,"pinned_notebook_receipt")
    context=hashlib.sha256(b"invented lab data / fixed seed recipe").hexdigest()
    nb={"nbformat":4,"cells":[{"id":"params","cell_type":"code","source":"rate=2","outputs":[]},{"id":"result","cell_type":"code","source":"print(rate*3)","outputs":[{"output_type":"stream","name":"stdout","text":"6\n"}]}]}
    plan={"context_sha256":context,"cells":[{"id":"params","depends_on":[]},{"id":"result","depends_on":["params"]}]}
    receipt=cue.current(nb,plan)
    drawplan={"worker_ids":["w1","w2"],"draws_per_worker":512,"context_sha256":context}
    draws=[]
    for i,w in enumerate(drawplan["worker_ids"]):
        rng=random.Random(201+i);raw=json.dumps([rng.randrange(80) for _ in range(512)]).encode()
        draws.append({"worker_id":w,"draws":512,"context_sha256":context,"sha256":hashlib.sha256(raw).hexdigest()})
    records=[]
    with tempfile.TemporaryDirectory() as td:
        root=Path(td);baseline=root/"approved";baseline.mkdir()
        dump(baseline/"notebook.ipynb",nb);dump(baseline/"samples.json",draws);dump(baseline/"result.json",{"score":6})
        approved=scan(baseline,"approved")
        for scenario in ["valid","stale_notebook","repeated_draws","changed_attachment","missing_result","missing_notebook","missing_samples","stale_before_freeze","repeated_before_freeze","missing_before_freeze"]:
            candidate=root/scenario;candidate.mkdir()
            n=copy.deepcopy(nb);w=copy.deepcopy(draws)
            if scenario in ("stale_notebook","stale_before_freeze"):n["cells"][0]["source"]="rate=4"
            if scenario in ("repeated_draws","repeated_before_freeze"):w[1]["sha256"]=w[0]["sha256"]
            if scenario!="missing_notebook":dump(candidate/"notebook.ipynb",n)
            if scenario!="missing_samples":dump(candidate/"samples.json",w)
            if scenario not in ("missing_result","missing_before_freeze"):dump(candidate/"result.json",{"score":7 if scenario=="changed_attachment" else 6})
            manifest=scan(candidate,"naively frozen") if scenario.endswith("before_freeze") else approved
            contract=root/(scenario+".json");dump(contract,{"manifest":manifest,"notebook_plan":plan,"notebook_receipts":receipt,"draw_plan":drawplan})
            pin=hashlib.sha256(contract.read_bytes()).hexdigest()
            cmd=[sys.executable,"-S","-B","-m","examples.research_delivery_gate",str(contract),str(candidate),"--require-contract-sha256",pin,"--cue-source",str(a.cue_source),"--rank-source",str(a.rank_source)]
            r=subprocess.run(cmd,capture_output=True,text=True,check=False)
            result=json.loads(r.stdout)
            want=0 if scenario=="valid" else 1
            assert r.returncode==want and result["accepted"]==(want==0)
            if scenario.endswith("before_freeze"):assert result["gates"]["delivery_matches"]
            records.append({"scenario":scenario,"exit":r.returncode,"gates":result["gates"]})
            if scenario=="valid":
                cmd[cmd.index(pin)]="0"*64
                bad=subprocess.run(cmd,capture_output=True,text=True,check=False)
                assert bad.returncode==2
                records.append({"scenario":"wrong_contract_pin","exit":bad.returncode})
                cmd[cmd.index("0"*64)]=pin
                cmd[cmd.index("--cue-source")+1]=str(a.rank_source)
                bad=subprocess.run(cmd,capture_output=True,text=True,check=False)
                assert bad.returncode==2
                records.append({"scenario":"wrong_companion_source","exit":bad.returncode})
    print(json.dumps(records,indent=2))
if __name__=="__main__":main()
