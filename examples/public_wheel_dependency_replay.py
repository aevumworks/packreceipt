"""Read-only calibration of dependency contracts on five pinned PyPI wheels."""
import argparse
from email.parser import BytesParser
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import zipfile

from packreceipt.wheel_dependency_review import compile_contract
from packreceipt.wheel_review import inspect

MANIFEST=Path(__file__).with_name("public-wheel-observed.json")


def replay(folder):
    results=[]
    with TemporaryDirectory() as tmp:
        root=Path(tmp)
        for i,row in enumerate(json.loads(MANIFEST.read_text(encoding="utf8"))):
            path=Path(folder)/row["filename"]
            with path.open("rb") as stream:raw=stream.read(row["size"]+1)
            if len(raw)!=row["size"] or hashlib.sha256(raw).hexdigest()!=row["sha256"]:
                raise ValueError("public artifact pin mismatch")
            out=root/f"{i}.json"
            report=compile_contract(path,out,row["sha256"])
            with zipfile.ZipFile(path) as archive:
                member,=[n for n in archive.namelist() if n.endswith(".dist-info/METADATA")]
                parsed=BytesParser().parsebytes(archive.read(member))
            independent={"requires_python":parsed.get("Requires-Python"),
                         "requires_dist":sorted(parsed.get_all("Requires-Dist",[])),
                         "provides_extra":sorted(parsed.get_all("Provides-Extra",[]))}
            contract=json.loads(out.read_bytes())
            result=inspect(path,dependency_contract=out,dependency_pin=report["contract_sha256"])
            if contract!=independent or not result["matched"] or path.read_bytes()!=raw:
                raise ValueError("independent calibration mismatch")
            results.append({"filename":row["filename"],"artifact_sha256":row["sha256"],
                            "contract_sha256":report["contract_sha256"],
                            "requires_dist_count":report["requires_dist_count"],
                            "provides_extra_count":report["provides_extra_count"],
                            "independent_metadata_match":True,"receipt_matches":True})
    return {"verified_wheels":len(results),"wheel_code_executed":False,"wheels":results}


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder",type=Path)
    print(json.dumps(replay(parser.parse_args().folder),sort_keys=True,indent=2))
