"""Read actual pinned public OpenAI wheels; never import or execute their code."""
import argparse
from importlib.metadata import distributions
import json
from pathlib import Path
from zipfile import ZipFile
from packreceipt.wheel_command_review import review

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("wheelhouse",type=Path);a=p.parse_args()
    pins=json.loads(Path(__file__).with_name("public-wheel-command-pins.json").read_text())
    rows=[]
    for pin in pins:
        wheel=a.wheelhouse/pin["filename"]
        if wheel.stat().st_size!=pin["bytes"]:raise ValueError("wrong wheel length")
        console=review(wheel,"console","openai",pin["sha256"])
        module=review(wheel,"python-module","openai",pin["sha256"])
        found=list(distributions(path=[str(wheel)]))
        if len(found)!=1 or found[0].metadata["Name"]!="openai" or found[0].version!=pin["version"]:raise ValueError("metadata identity")
        entries=[e.value for e in found[0].entry_points if e.group=="console_scripts" and e.name=="openai"]
        if bool(entries)!=console["matched"]:raise ValueError("independent metadata disagreement")
        with ZipFile(wheel) as z:
            old=[n for n in z.namelist() if n.endswith("openai/lib/_old_api.py")]
            advice=bool(old and b"`openai migrate`" in z.read(old[0]))
            if module["matched"]!=("openai/__main__.py" in z.namelist()):raise ValueError("independent module disagreement")
        rows.append({"version":pin["version"],"sha256":pin["sha256"],"record_valid":console["record_matches"] and module["record_matches"],
                     "old_api_migrate_advice_literal":advice,"console":console["launcher_status"],
                     "python_module":module["launcher_status"],"console_metadata_targets":entries})
    print(json.dumps({"rows":rows,"scope":"wheel declarations only; no subcommand or installed PATH assertion"},indent=2,sort_keys=True))
if __name__=="__main__":main()
