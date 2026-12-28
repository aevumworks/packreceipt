"""Invoke the packaged native Node resolver with a pinned independent contract."""
import hashlib
from importlib.resources import as_file, files
import json
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from .core import unique_json_object

def review(root, contract, contract_sha256):
    if not isinstance(contract_sha256,str) or not re.fullmatch("[0-9a-f]{64}", contract_sha256):
        raise ValueError("invalid independent contract digest")
    with Path(contract).open("rb") as stream:
        raw=stream.read(65537)
    if len(raw)>65536 or hashlib.sha256(raw).hexdigest()!=contract_sha256:
        raise ValueError("contract digest or size mismatch")
    approved=json.loads(raw.decode("utf-8"),object_pairs_hook=unique_json_object)
    if not isinstance(approved,dict) or set(approved)!={"caller","specifier","mode","target","sha256"}:
        raise ValueError("invalid contract fields")
    node=shutil.which("node")
    if not node:
        raise RuntimeError("Node 24 required")
    env=dict(os.environ)
    for key in ("NODE_OPTIONS","NODE_PATH","NODE_V8_COVERAGE","NODE_COMPILE_CACHE"):
        env.pop(key,None)
    env["NODE_DISABLE_COMPILE_CACHE"]="1"
    with tempfile.TemporaryDirectory(prefix="packreceipt-node-") as tmp, as_file(files("packreceipt").joinpath("node_import_review.mjs")) as script:
        pinned=Path(tmp)/"approved.json"
        pinned.write_bytes(raw)
        proc=subprocess.run([node,"--experimental-import-meta-resolve",str(script),str(Path(root).resolve()),str(pinned)],
            cwd=tmp,env=env,capture_output=True,timeout=20,check=False)
    if proc.returncode not in (0,1) or len(proc.stdout)>65536:
        raise RuntimeError("native resolution unavailable")
    result=json.loads(proc.stdout.decode("utf-8"),object_pairs_hook=unique_json_object)
    if not isinstance(result,dict) or type(result.get("matched")) is not bool or result["matched"]!=(proc.returncode==0):
        raise ValueError("invalid native receipt")
    return result
