"""Synthetic fixture and exact receiver oracle for the artifact handoff workflow."""

import argparse
import json
from pathlib import Path
import subprocess
import sys

PAYLOAD = {
    "report.html": b"<p>Sample delivery</p>\n",
    "assets/theme.css": b"p { color: navy; }\n",
    ".report-index": b"report.html\nassets/theme.css\n",
}


def file_map(root):
    return {path.relative_to(root).as_posix(): path.read_bytes()
            for path in root.rglob("*") if path.is_file()}


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def cli(*args):
    return subprocess.run([sys.executable, "-m", "packreceipt", *map(str, args)],
                          check=False).returncode


def prepare(root):
    root.mkdir()
    payload = root / "stage" / "payload"
    for path, data in PAYLOAD.items():
        target = payload / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    require(file_map(payload) == PAYLOAD, "Producer fixture incomplete")
    require(cli("scan", payload, "--out", root / "receipt.json") == 0,
            "Source scan failed")


def verify(root):
    variants = {
        "default": ({p: b for p, b in PAYLOAD.items() if not p.startswith(".")}, 1,
                    {"modified": 0, "moved": 0, "added": 0, "removed": 1, "unchanged": 2}),
        "complete": (PAYLOAD, 0,
                     {"modified": 0, "moved": 0, "added": 0, "removed": 0, "unchanged": 3}),
        "parent": ({"payload/" + p: b for p, b in PAYLOAD.items()}, 1,
                   {"modified": 0, "moved": 3, "added": 0, "removed": 0, "unchanged": 0}),
    }
    receipt = root / "received-receipt" / "receipt.json"
    for name, (expected, code, counts) in variants.items():
        folder = root / "received" / name
        actual = file_map(folder)
        require(actual == expected, f"{name}: unexpected downloaded paths or bytes")
        report = root / f"{name}.json"
        observed = cli("verify", receipt, folder, "--html", root / f"{name}.html",
                       "--json", report)
        require(observed == code, f"{name}: expected status {code}, got {observed}")
        result = json.loads(report.read_text(encoding="utf-8"))
        require(result["counts"] == counts, f"{name}: unexpected receipt counts")
        print(f"{name}: paths={sorted(actual)}, receipt_exit={observed}, counts={counts}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("prepare", "verify"))
    parser.add_argument("root", type=Path)
    args = parser.parse_args()
    (prepare if args.mode == "prepare" else verify)(args.root)
