"""Actual isolated pytest required_plugins registration versus plugin source."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from packreceipt.import_origin_review import compile_contract, review as import_review
from packreceipt.wheel_plugin_review import review as plugin_review
from packreceipt.wheel_target_review import review as target_review

NAME = "receiptpytestplugin"
GROUP = "pytest11"
ALIAS = "receipt-demo"
PACKAGE = """[build-system]
requires=["setuptools","wheel"]
build-backend="setuptools.build_meta"
[project]
name="receiptpytestplugin"
version="0.0.1"
[project.entry-points.pytest11]
receipt-demo="receiptpytestplugin"
[tool.setuptools]
packages=["receiptpytestplugin"]
"""
# Only this authored fictional plugin writes its own import/hook markers.
PLUGIN = """import os,json
from pathlib import Path
def log(event):
    with Path(os.environ["RECEIPT_FIXTURE_TRACE"]).open("a",encoding="utf8") as f:
        f.write(json.dumps({"event":event,"marker":%r,"source":__file__})+"\\n")
log("import")
def pytest_configure(config):
    log("configure")
"""
TEST = """import json,os
from pathlib import Path
def test_fixture(request):
    ds=[{"name":d.project_name,"version":d.version} for p,d in request.config.pluginmanager.list_plugin_distinfo()]
    Path(os.environ["RECEIPT_FIXTURE_DIST"]).write_text(json.dumps(ds),encoding="utf8")
    assert True
"""
CHILD = """import sys
sys.path[:0]=sys.argv[1:4]
import pytest,pluggy
if (pytest.__version__,pluggy.__version__)!=("9.0.2","1.6.0"):
    raise SystemExit("exact pytest and pluggy versions required")
raise SystemExit(pytest.main(sys.argv[4:]))
"""


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def replay(deps):
    deps = Path(deps).resolve()
    with TemporaryDirectory(prefix="pytest-binding-") as tmp:
        root = Path(tmp)
        env = {k: v for k, v in os.environ.items()
               if not k.startswith(("PYTEST_", "PYTHON"))}
        env.update(PIP_NO_INDEX="1", PIP_DISABLE_PIP_VERSION_CHECK="1", PYTHONNOUSERSITE="1")

        def run(args, **kwargs):
            return subprocess.run([sys.executable, *args], capture_output=True, text=True,
                                  timeout=60, env=kwargs.pop("env", env), **kwargs)

        source = root / "source"
        package = source / NAME
        package.mkdir(parents=True)
        (package / "__init__.py").write_text(PLUGIN % "APPROVED", encoding="utf8")
        (source / "pyproject.toml").write_text(PACKAGE, encoding="utf8")
        output = root / "wheelhouse"
        output.mkdir()
        built = run(["-m", "pip", "wheel", "--no-index", "--no-deps",
                     "--no-build-isolation", "-w", str(output), str(source)])
        if built.returncode:
            raise ValueError(built.stderr)
        wheel, = output.glob("*.whl")
        pin = digest(wheel)
        installed = root / "installed"
        result = run(["-m", "pip", "install", "--no-index", "--no-deps",
                      "--target", str(installed), str(wheel)])
        if result.returncode:
            raise ValueError(result.stderr)
        contract = {"group": GROUP, "wheels": {wheel.name: pin},
                    "entries": {ALIAS: {"wheel": wheel.name, "target": NAME}}}
        raw = json.dumps(contract, sort_keys=True).encode()
        contract_pin = hashlib.sha256(raw).hexdigest()
        if not plugin_review([wheel], raw, contract_pin)["matched"]:
            raise ValueError("wrong module-only declaration")
        source_contract = root / "source-contract.json"
        source_pin = compile_contract(wheel, pin, NAME, 1, source_contract)["contract_sha256"]
        testdir = root / "tests"
        testdir.mkdir()
        (testdir / "pytest.ini").write_text(
            "[pytest]\nrequired_plugins = receiptpytestplugin==0.0.1\n", encoding="utf8")
        (testdir / "test_fixture.py").write_text(TEST, encoding="utf8")
        rows = []
        for name, shadow, disable, requested in (
            ("normal", False, False, None),
            ("shadow", True, False, None),
            ("alias", False, True, ALIAS),
            ("module", False, True, NAME),
        ):
            earlier = root / name
            earlier.mkdir()
            if shadow:
                p = earlier / NAME
                p.mkdir()
                (p / "__init__.py").write_text(PLUGIN % "OTHER", encoding="utf8")
            trace = root / (name + ".jsonl")
            dist = root / (name + ".json")
            child_env = {**env, "RECEIPT_FIXTURE_TRACE": str(trace),
                         "RECEIPT_FIXTURE_DIST": str(dist)}
            if disable:
                child_env["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"
            args = ["-I", "-S", "-B", "-c", CHILD, str(earlier), str(installed),
                    str(deps), "-q", "-p", "no:cacheprovider", "-c", "pytest.ini", "test_fixture.py"]
            if requested:
                args.extend(["-p", requested])
            result = run(args, env=child_env, cwd=testdir)
            traces = [json.loads(line) for line in trace.read_text().splitlines()] if trace.exists() else []
            for event in traces:
                origin = Path(event.pop("source")).resolve()
                indices = [i for i, base in enumerate((earlier, installed))
                           if origin.is_relative_to(base.resolve())]
                if len(indices) != 1:
                    raise ValueError("unexpected plugin origin")
                event["root_index"] = indices[0]
            observed = {"case": name, "pytest_exit": result.returncode,
                        "registered": json.loads(dist.read_text()) if dist.exists() else None,
                        "trace": traces,
                        "source_binding_matches": import_review(source_contract, source_pin,
                                                               [earlier, installed])["matched"],
                        "wheel_roster_matches": plugin_review([wheel], raw, contract_pin)["matched"],
                        "installed_target_matches": target_review(wheel, pin, installed)["matched"],
                        "missing_required": "Missing required plugins: receiptpytestplugin==0.0.1" in result.stderr}
            # Explicit independent oracle, including the early-failure trace.
            direct = name == "module"
            expected_events = ["import"] if direct else ["import", "configure"]
            expected_trace = [{"event": event, "marker": "OTHER" if shadow else "APPROVED",
                               "root_index": 0 if shadow else 1} for event in expected_events]
            if (observed["pytest_exit"] != (4 if direct else 0)
                    or observed["trace"] != expected_trace
                    or observed["registered"] != (None if direct else [{"name": NAME, "version": "0.0.1"}])
                    or observed["source_binding_matches"] != (not shadow)
                    or observed["missing_required"] != direct
                    or not observed["wheel_roster_matches"]
                    or not observed["installed_target_matches"]):
                raise ValueError("native pytest registration/source control differs: " + name)
            rows.append(observed)
        if digest(wheel) != pin:
            raise ValueError("approved wheel changed")
        return rows


if __name__ == "__main__":
    print(json.dumps(replay(sys.argv[1]), indent=2, sort_keys=True))
