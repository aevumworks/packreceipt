"""An approved installed plugin declaration need not bind to its owning source."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from examples.wheel_plugin_group_replay import GROUP, PACKAGE
from packreceipt.import_origin_review import compile_contract, review as import_review
from packreceipt.wheel_plugin_review import review as plugin_review
from packreceipt.wheel_target_review import review as target_review

NAME = "receiptplugin"
TARGET = NAME + ":lookup"
GOOD = b"def lookup():\n    return 'APPROVED'\n"
OTHER = b"def lookup():\n    return 'OTHER'\n"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def replay():
    with TemporaryDirectory(prefix="plugin-binding-") as folder:
        root = Path(folder)
        env = {**os.environ, "PIP_NO_INDEX": "1", "PIP_DISABLE_PIP_VERSION_CHECK": "1",
               "PYTHONNOUSERSITE": "1"}

        def run(args):
            r = subprocess.run([sys.executable, *args], capture_output=True, text=True,
                               env=env, timeout=60)
            if r.returncode:
                raise ValueError(r.stderr)
            return r.stdout

        source = root / "source"
        package = source / NAME
        package.mkdir(parents=True)
        (package / "__init__.py").write_bytes(GOOD)
        (source / "pyproject.toml").write_text(
            PACKAGE.format(name=NAME, group=GROUP), encoding="utf8")
        output = root / "wheelhouse"
        output.mkdir()
        run(["-m", "pip", "wheel", "--no-index", "--no-deps", "--no-build-isolation",
             "-w", str(output), str(source)])
        wheel, = output.glob("*.whl")
        pin = digest(wheel)
        installed = root / "installed"
        run(["-m", "pip", "install", "--no-index", "--no-deps", "--target", str(installed),
             str(wheel)])
        contract = {"group": GROUP, "wheels": {wheel.name: pin},
                    "entries": {"lookup": {"wheel": wheel.name, "target": TARGET}}}
        raw = json.dumps(contract, sort_keys=True).encode()
        plugin = plugin_review([wheel], raw, hashlib.sha256(raw).hexdigest())
        if not plugin["matched"]:
            raise ValueError("approved wheel plugin roster does not match")
        target = target_review(wheel, pin, installed)
        if not target["matched"]:
            raise ValueError("approved installed target does not match")
        source_contract = root / "source-contract.json"
        source_pin = compile_contract(wheel, pin, NAME, 1, source_contract)["contract_sha256"]
        probe = r"""
import importlib.metadata as m,json,sys
roots=sys.argv[1:]
sys.path[:0]=roots
eps=[e for d in m.distributions(path=roots) for e in d.entry_points
     if e.group=="receipt_fixture.plugins" and e.name=="lookup"]
if len(eps)!=1:raise RuntimeError("not exactly one declaration")
fn=eps[0].load()
module=sys.modules[fn.__module__]
from pathlib import Path
origin=Path(module.__file__).resolve()
owner=next(i for i,p in enumerate(roots) if origin.is_relative_to(Path(p).resolve()))
print(json.dumps({"metadata_count":len(eps),"declared_target":eps[0].value,
                  "declared_owner":eps[0].dist.metadata["Name"],
                  "module_root_index":owner,"result":fn()}))
"""
        rows = []
        for name, content, kind in (("clean", None, "empty"),
                                    ("identical_shadow", GOOD, "regular"),
                                    ("different_shadow", OTHER, "regular"),
                                    ("namespace_only", None, "namespace")):
            earlier = root / name
            earlier.mkdir()
            if kind != "empty":
                (earlier / NAME).mkdir()
            if kind == "regular":
                (earlier / NAME / "__init__.py").write_bytes(content)
            roots = [earlier, installed]
            review = import_review(source_contract, source_pin, roots)
            native = json.loads(run(["-I", "-S", "-B", "-c", probe, *map(str, roots)]))
            expected = kind != "regular"
            if (review["matched"] != expected or native["module_root_index"] != int(expected)
                    or native["metadata_count"] != 1 or native["declared_target"] != TARGET
                    or native["declared_owner"] != NAME):
                raise ValueError("native and independently approved source evidence differ")
            rows.append({"case": name, "wheel_plugin_roster_matches": plugin["matched"],
                         "installed_target_matches": target_review(wheel, pin, installed)["matched"],
                         "source_binding_matches": review["matched"], "native": native})
        if [r["native"]["result"] for r in rows] != ["APPROVED", "APPROVED", "OTHER", "APPROVED"]:
            raise ValueError("unexpected authored fixture behavior")
        if not all(r["installed_target_matches"] for r in rows):
            raise ValueError("installed target changed")
        if digest(wheel) != pin:
            raise ValueError("approved wheel changed")
        return rows


if __name__ == "__main__":
    print(json.dumps(replay(), indent=2, sort_keys=True))
