"""Two equal-size reports must retain their artifact namespaces."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

PAYLOAD = {"merge-fixture-linux/report.json": b'{"os":"linux","ok":true}\n',
           "merge-fixture-other/report.json": b'{"os":"other","ok":true}\n'}


def file_map(root):
    return {p.relative_to(root).as_posix(): p.read_bytes()
            for p in root.rglob("*") if p.is_file()}


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def cli(*args):
    return subprocess.run([sys.executable, "-m", "packreceipt", *map(str, args)],
                          check=False).returncode


def prepare(root):
    root.mkdir()
    for name, data in PAYLOAD.items():
        p = root / "stage" / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)
    require(file_map(root / "stage") == PAYLOAD, "fixture mismatch")
    require(cli("scan", root / "stage", "--out", root / "receipt.json") == 0,
            "sender scan failed")


def verify(root, outcome):
    separate = root / "separate"
    require(file_map(separate) == PAYLOAD, "namespaced download mismatch")
    receipt = root / "receipt.json"
    for name in ("separate", "merged"):
        destination = root / name
        if name == "merged" and outcome != "success":
            print(json.dumps({"merge_action": outcome, "merge_receipt": "not evaluated"}))
            continue
        code = cli("verify", receipt, destination, "--html", root / (name+".html"),
                   "--json", root / (name+".json"))
        require(code == (0 if name == "separate" else 1),
                f"{name}: unexpected receipt exit {code}")
        found = file_map(destination)
        print(json.dumps({"layout": name, "receipt_exit": code,
                          "files": {p: hashlib.sha256(b).hexdigest()
                                    for p,b in sorted(found.items())},
                          "matches": {p: [k for k,v in PAYLOAD.items() if v == b]
                                      for p,b in sorted(found.items())}}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("prepare", "verify"))
    parser.add_argument("root", type=Path)
    parser.add_argument("--merge-outcome", choices=("success", "failure", "cancelled", "skipped"),
                        default="success")
    args = parser.parse_args()
    if args.mode == "prepare":
        prepare(args.root)
    else:
        verify(args.root, args.merge_outcome)
