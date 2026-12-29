"""Replay public base bytes plus local synthetic upper layers; no extraction."""
import gzip
import hashlib
import io
import json
from pathlib import Path
import sys
import tarfile

sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from packreceipt.oci_path_projection import project


def layer(items):
    out=io.BytesIO()
    with tarfile.open(fileobj=out,mode="w") as tar:
        for path, value in items:
            entry=tarfile.TarInfo(path)
            entry.size=len(value)
            tar.addfile(entry,io.BytesIO(value))
    return out.getvalue()


def main():
    if len(sys.argv)!=2:
        raise SystemExit("usage: project_alpine_path.py <fixed-public-layer.blob>")
    with Path(sys.argv[1]).open("rb") as f:
        compressed=f.read(3794376)
    if hashlib.sha256(compressed).hexdigest()!="710f3da1112f360bed5d2908205aeee86b9d04ecd471354cf7049a2f0bdb5c72":
        raise SystemExit("unexpected public layer bytes")
    with gzip.GzipFile(fileobj=io.BytesIO(compressed)) as f:
        original=f.read(8587265)
    if hashlib.sha256(original).hexdigest()!="fdc5834cb53a4bde074c41b5baf85f9d5cece29df379fecafea8c396ba8c29d9":
        raise SystemExit("unexpected public layer DiffID")
    target="etc/alpine-release"
    base="e758029138089636b1bf6186a6a3af9496489bb1509f9a125a5d29ac759f5898"
    new=hashlib.sha256(b"fictional").hexdigest()
    cases=[
        ("actual",[],base),
        ("removed",[("etc/.wh.alpine-release",b"")],None),
        ("opaque",[("etc/.wh..wh..opq",b"")],None),
        ("replaced",[("etc/.wh.alpine-release",b""),(target,b"fictional")],new),
        ("whiteout_after",[(target,b"fictional"),("etc/.wh.alpine-release",b"")],new),
        ("unrelated",[("etc/.wh.other",b"")],base),
    ]
    result={}
    for label,items,expected in cases:
        observed=project([original]+([layer(items)] if items else []),target)
        digest=observed["file"]["sha256"] if observed["present"] else None
        if digest!=expected:
            raise SystemExit("unexpected path projection")
        result[label]=observed
    print(json.dumps(result,sort_keys=True))


if __name__=="__main__":
    main()
