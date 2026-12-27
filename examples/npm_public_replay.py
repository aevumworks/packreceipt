"""Checksum-pinned public npm archives: read-only targets and metadata-only native resolution."""
import argparse
import base64
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import tarfile
import tempfile
from packreceipt.npm_export_review import inspect, relative, bounded, LIMIT


PINS = Path(__file__).with_name("npm-public-contracts.json")


def replay(folder):
    pins=json.loads(PINS.read_text(encoding="utf8"));out={}
    with tempfile.TemporaryDirectory(prefix="packreceipt-npm-stub-") as tmp:
        workspace=Path(tmp)
        for pin in pins:
            path=folder/pin["file"];raw=bounded(path,LIMIT)
            if 'sha512-'+base64.b64encode(hashlib.sha512(raw).digest()).decode()!=pin["integrity"]:
                raise ValueError("public archive integrity mismatch")
            receipt=inspect(path,pin["contract"])
            assert receipt["matched"]
            pkg=pin["contract"]["package"]
            target=workspace/"node_modules"/pkg;target.mkdir(parents=True)
            # No third-party source bytes are written or executed. Only JSON
            # resolver metadata and empty ordinary file placeholders.
            with tarfile.open(fileobj=io.BytesIO(raw),mode="r:gz") as ar:
                meta=json.load(ar.extractfile("package/package.json"))
                for member in ar:
                    if member.isfile() and member.name!="package/package.json":
                        local=target/relative(member.name[len("package/"):])
                        local.parent.mkdir(parents=True,exist_ok=True)
                        local.touch(exist_ok=False)
            stub={k:meta[k] for k in ("name","type","exports") if k in meta}
            (target/"package.json").write_text(json.dumps(stub),encoding="utf8")
            observed=[]
            for want,row in zip(pin["contract"]["targets"],receipt["targets"]):
                spec=pkg if want["subpath"]=="." else pkg+want["subpath"][1:]
                if want["mode"]=="import":
                    js="import { fileURLToPath } from 'node:url'; console.log(fileURLToPath(import.meta.resolve("+json.dumps(spec)+")))"
                    mode="module"
                else:
                    js="console.log(require.resolve("+json.dumps(spec)+"))";mode="commonjs"
                env=os.environ.copy();env.pop("NODE_OPTIONS",None)
                native=subprocess.run(["node","--input-type="+mode,"-e",js],cwd=workspace,env=env,
                                      capture_output=True,check=True,text=True,timeout=20)
                actual=Path(native.stdout.strip()).relative_to(target).as_posix()
                assert actual==want["path"]==row["selected_path"] and (target/actual).is_file()
                observed.append({"mode":want["mode"],"subpath":want["subpath"],"path":actual,"source_bytes_match":row["sha256_matches"]})
            assert path.read_bytes()==raw
            out[pkg]={"archive_bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest(),
                      "targets":observed,"matched":receipt["matched"]}
    return out


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("folder",type=Path)
    a=p.parse_args();print(json.dumps(replay(a.folder),indent=2,sort_keys=True))


if __name__=="__main__":main()
