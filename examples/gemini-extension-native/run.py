"""Replay pinned public functions; takes explicitly downloaded source files."""
import argparse
import hashlib
import json
import sys
from pathlib import Path
import subprocess
import tempfile

PINS = (
    "184cf9dfdaca97c1208082c9b116b8a0aa3cf6c6d23b555bc9ebebde21a706f9",
    "a21d4c16e712e92b707ecae434fa94fb2ae5feb339358fa098f50ff9836bb26e",
    "66c10235ffa5182ffb4063c790a184ce5f8b68c193b7a62e9f80f0bedee92cb5",
)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("new", type=Path)
    p.add_argument("manager", type=Path)
    p.add_argument("template_manifest", type=Path)
    a = p.parse_args()
    sources = [x.read_bytes() for x in (a.new, a.manager, a.template_manifest)]
    if tuple(hashlib.sha256(x).hexdigest() for x in sources) != PINS:
        p.error("Source pin mismatch")
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        native = root/"native"
        template = native/"examples"/"custom-commands"
        template.mkdir(parents=True)
        template.joinpath("gemini-extension.json").write_bytes(sources[2])
        s = sources[0].decode().replace(
            "import { debugLogger } from '@google/gemini-cli-core';",
            "import { debugLogger } from './stub.mjs';").replace(
            "import { exitCli } from '../utils.js';",
            "import { exitCli } from './stub.mjs';")
        native.joinpath("new.ts").write_text(s, encoding="utf-8")
        part = sources[1].decode().split("function validateName(name: string) {", 1)[1].split("\n}\n", 1)[0]
        native.joinpath("validate.ts").write_text(
            "export function validateName(name: string) {" + part + "\n}\n", encoding="utf-8")
        native.joinpath("stub.mjs").write_text(
            'export const log=[]; export const debugLogger={log:(x)=>log.push(x)};'
            'export async function exitCli(){log.push("exitCli");}', encoding="utf-8")
        native.joinpath("replay.mjs").write_bytes(Path(__file__).with_name("replay.mjs").read_bytes())
        delivery = root/"delivery"
        delivery.mkdir()
        result = subprocess.run(["node","--experimental-strip-types",str(native/"replay.mjs"),str(delivery)],
                                check=True, capture_output=True, text=True, encoding="utf-8")
        result = json.loads(result.stdout)
        names = ["my-ext","MYext3","letters9","a","my_ext","my.ext","my ext","示例","my+ext"]
        contract = []
        for i, name in enumerate(names):
            contract.append({"directory": f"{i}/plain/{name}",
                             "name": name if i < 4 else f"plain-{i}", "version": "1.0.0"})
            contract.append({"directory": f"{i}/template/{name}",
                             "name": f"template-{i}", "version": "1.0.0"})
        contract_path = root/"approved.json"
        contract_path.write_text(json.dumps(contract), encoding="utf-8")
        receipt = subprocess.run([sys.executable,"-B","-m",
                                  "examples.gemini_extension_identity_review",
                                  str(delivery),str(contract_path)],
                                 cwd=Path(__file__).resolve().parents[2],
                                 capture_output=True, text=True, encoding="utf-8")
        if receipt.returncode != 1:
            raise RuntimeError("Native manifests must not satisfy the independent roster")
        evidence = json.loads(receipt.stdout)
        if (sum(not x["differences"] for x in evidence["results"]) != 4
                or len(evidence["duplicate_identity_groups"]) != 1
                or len(evidence["duplicate_identity_groups"][0]) != 9
                or sum("invalid_name" in x["differences"] for x in evidence["results"]) != 5):
            raise RuntimeError("Unexpected native identity evidence")
        print(json.dumps({"native":result,"receipt":evidence}, ensure_ascii=True, indent=2))


if __name__ == "__main__":
    main()
