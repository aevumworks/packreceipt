"""Compare actual candidate URLs with the two exact official release checksum lists."""
import argparse,json
from pathlib import Path
from packreceipt.python_build_manifest import review

ROOT=Path(__file__).parent
TAGS=("20261211","20261215")
PINS=("e05f56ba039170d4c6353b8afa5511f4edda3be7bea13c8650676c52c6854133","2184efafbdad3ec0622faf787de467509246f7c03f583a72ba7ffcd8cb461d76")

def replay(paths):
    catalogs=[json.loads((ROOT/f"uv-python-candidate-{v}.json").read_bytes()) for v in ("01315","0140")]
    manifests=[Path(p).read_bytes() for p in paths]
    records=[]
    for a,b in zip(*(x["records"] for x in catalogs)):
        if not a["selected"] or not b["selected"] or a["selected"]["url"]==b["selected"]["url"]:continue
        if a["selected"]["key"]!=b["selected"]["key"]:raise ValueError("expected repeated version key")
        results=[review(r["selected"]["url"],tag,raw,pin) for r,tag,raw,pin in zip((a,b),TAGS,manifests,PINS)]
        if not all(r["matched"] for r in results):raise ValueError("missing manifest declaration")
        records.append({"key":a["selected"]["key"],"old":results[0],"new":results[1],
                        "declared_digest_changed":results[0]["declared_sha256"]!=results[1]["declared_sha256"]})
    return {"records":records,"artifact_downloaded":False,"payload_verified":False}
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("old");p.add_argument("new");a=p.parse_args()
    print(json.dumps(replay((a.old,a.new)),indent=2,sort_keys=True))
