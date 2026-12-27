"""A pip-free, install-free local-directory lock trial (Python 3.11+)."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def trial():
    if sys.version_info < (3, 11):
        raise RuntimeError("Python 3.11+ required")
    with TemporaryDirectory(prefix="packreceipt-local-trial-") as tmp:
        base = Path(tmp).resolve()
        origin = base / "approved workspace"
        (origin / "locks").mkdir(parents=True)
        (origin / "project").mkdir()
        lock = origin / "locks/pylock.toml"
        lock.write_bytes(b'lock-version="1.0"\ncreated-by="fictional-trial"\n'
                         b'packages=[{name="demo",directory={path="../project"}}]\n')
        (origin / "project/payload.py").write_bytes(b'VALUE = "approved"\n')
        (origin / "project/README.md").write_bytes(b'Example project\n')
        pin = sha(lock)
        contract = base / "approval.json"

        def call(*args, expect):
            proc = subprocess.run([sys.executable, "-S", "-B", "-m", "packreceipt", *map(str, args)],
                                  cwd=ROOT, capture_output=True, timeout=30)
            if proc.returncode != expect:
                raise RuntimeError(f"expected exit {expect}, got {proc.returncode}: {proc.stderr!r}")
            return json.loads(proc.stdout) if proc.stdout else None

        call("pip-local-source-contract", origin, lock, "--require-lock-sha256", pin,
             "--out", contract, expect=0)
        approved = sha(contract)
        receiver = base / "received 中文"
        shutil.copytree(origin, receiver)
        current_lock = receiver / "locks/pylock.toml"

        def verify(expect, contract_pin=approved):
            return call("pip-local-source-review", receiver, current_lock, contract,
                        "--require-contract-sha256", contract_pin, expect=expect)

        exact = verify(0)
        (receiver / "project/payload.py").write_bytes(b'VALUE = "received"\n')
        (receiver / "project/README.md").unlink()
        (receiver / "project/new.txt").write_bytes(b"unexpected file\n")
        drift = verify(1)
        verify(2, "0" * 64)
        if exact["matched"] is not True or drift["matched"] is not False:
            raise RuntimeError("unexpected receipt match")
        package = drift["packages"]["demo"]
        expected = {"changed": ["payload.py"], "removed": ["README.md"], "added": ["new.txt"]}
        if any(package[k] != v for k, v in expected.items()):
            raise RuntimeError("wrong drift evidence")
        if sha(current_lock) != pin or sha(lock) != pin or sha(contract) != approved:
            raise RuntimeError("immutable approval changed")
        if (origin / "project/payload.py").read_bytes() != b'VALUE = "approved"\n':
            raise RuntimeError("original source changed")
        return {"lock_unchanged": True, "approved_source_preserved": True,
                "relocated_exact_exit": 0, "changed_source_exit": 1,
                "wrong_contract_pin_exit": 2, "differences": expected,
                "pip_or_build_backend_invoked": False}


if __name__ == "__main__":
    print(json.dumps(trial(), indent=2, sort_keys=True))
