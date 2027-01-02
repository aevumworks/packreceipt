"""Actual local disposable rclone copy acceptance; no remote or user files."""
import json,sys,tempfile,subprocess
from pathlib import Path
from examples.literal_name_delivery import review,inventory
def replay(binary):
    b=str(Path(binary).resolve());rows=[]
    rulesets=[["prefix=pre-"],["suffix=-v2"],["prefix="],["suffix="],["prefix=中 "],["suffix=β"],
              ["prefix=a=b"],["suffix==v2"],["prefix=left=right="],["suffix=.=."],
              ["prefix=x","suffix=y"],["prefix=a=b","suffix=-v2"]]
    with tempfile.TemporaryDirectory() as d:
        p=Path(d);src=p/"source";src.mkdir();config=p/"rclone.conf";config.touch()
        for n in ["a.txt","中 文.txt","x=y.dat"]:(src/n).write_text("fictional "+n,encoding="utf8")
        before=inventory(src)
        for i,rules in enumerate(rulesets):
            dst=p/f"dest{i}";dst.mkdir()
            args=[b,"copy",str(src),str(dst),"--config",str(config)]
            for rule in rules:args.extend(["--name-transform",rule])
            x=subprocess.run(args,capture_output=True,text=True,timeout=20)
            result=review(src,dst,rules)
            rows.append({"rules":rules,"native_exit":x.returncode,"parse_rejection":"too many values" in x.stderr,
                         "actual_names":sorted(inventory(dst)),**result})
            assert before==inventory(src)
    return {"rclone":subprocess.check_output([b,"version"],text=True).splitlines()[0],"rows":rows}
if __name__=="__main__":print(json.dumps(replay(sys.argv[1]),ensure_ascii=False,indent=2))
