import copy
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from examples.recovery_handoff_replay import manifest_from_recovery
from packreceipt.core import ReceiptError


class RecoveryRosterProjectionTests(unittest.TestCase):
    def test_exact_scope_and_independent_pins(self):
        pin, receipt_pin = "a" * 64, "b" * 64
        plan = {"version": 1, "inputs": [{"id": "a", "artifacts": [{"path": "a.json"}]},
                           {"id": "b", "artifacts": [{"path": "b.json"}, {"path": "b.bin"}]}]}
        rows = [{"input_id": ident, "source_stage": stage, "path": path,
                 "size": len(data), "sha256": hashlib.sha256(data).hexdigest()}
                for ident, stage, path, data in (
                    ("a", "original", "a.json", b"{}"),
                    ("b", "recovered", "b.json", b'{"id":"b"}'),
                    ("b", "recovered", "b.bin", b"OK"),
                )]
        logical = {"version": 1, "phase": "recovery_verification", "artifacts_match": True,
                   "producer_executed": False, "stage_identities_stable": True, "unmatched_inputs": [],
                   "source_contract_sha256": pin, "receipt_sha256": receipt_pin,
                   "selected_byte_roster": rows}
        def project(value):
            return manifest_from_recovery(value, plan, {"b"}, pin, receipt_pin)
        actual = project(logical)
        self.assertEqual(actual["files"], sorted(
            [{k: r[k] for k in ("path", "size", "sha256")} for r in rows],
            key=lambda r: r["path"]))
        for change in (
            lambda v: v.update(artifacts_match=False),
            lambda v: v.update(receipt_sha256="c"*64),
            lambda v: v.update(source_contract_sha256="c"*64),
            lambda v: v.update(producer_executed=True),
            lambda v: v.update(stage_identities_stable=False),
            lambda v: v.update(unmatched_inputs=["b"]),
            lambda v: v.update(selected_byte_roster=None),
            lambda v: v["selected_byte_roster"].pop(),
            lambda v: v["selected_byte_roster"][1].update(source_stage="original"),
            lambda v: v["selected_byte_roster"][1].update(input_id="a"),
            lambda v: v["selected_byte_roster"][1].update(path="a.json"),
            lambda v: v["selected_byte_roster"][1].update(sha256="not-digest"),
        ):
            bad = copy.deepcopy(logical)
            change(bad)
            with self.subTest(bad=bad), self.assertRaises(ReceiptError):
                project(bad)

    def test_projection_cli_requires_pinned_receipt_and_explicit_scope(self):
        repository = Path(__file__).resolve().parents[1]
        with TemporaryDirectory(prefix="recovery-projection-") as tmp:
            folder = Path(tmp)
            plan = {"version": 1, "inputs": [{"id": "a", "artifacts": [{"path": "a.json"}]}]}
            raw = json.dumps(plan).encode("utf-8")
            origin = folder / "plan.json"
            origin.write_bytes(raw)
            pin = hashlib.sha256(raw).hexdigest()
            initial_pin = "b" * 64
            receipt = {"version": 1, "phase": "recovery_verification", "artifacts_match": True,
                       "producer_executed": False, "stage_identities_stable": True, "unmatched_inputs": [],
                       "source_contract_sha256": pin, "receipt_sha256": initial_pin,
                       "selected_byte_roster": [{"path": "a.json", "input_id": "a", "source_stage": "recovered",
                                                 "size": 2, "sha256": hashlib.sha256(b"{}").hexdigest()}]}
            raw_receipt = json.dumps(receipt).encode("utf-8")
            path = folder / "recovery.json"
            path.write_bytes(raw_receipt)
            receipt_pin = hashlib.sha256(raw_receipt).hexdigest()
            args = [sys.executable, "-S", "-B", "-m", "examples.project_recovery_roster",
                    "--contract", str(origin), "--require-contract-sha256", pin,
                    "--require-initial-receipt-sha256", initial_pin,
                    "--recovery-receipt", str(path), "--require-recovery-sha256", receipt_pin,
                    "--selected-id", "a"]
            def run(*extra):
                return subprocess.run(args+list(extra), cwd=repository, capture_output=True,
                                      text=True, timeout=20)
            good = run()
            self.assertEqual(good.returncode, 0, good.stderr)
            self.assertEqual(json.loads(good.stdout)["files"][0]["sha256"], receipt["selected_byte_roster"][0]["sha256"])
            denied = run("--selected-id", "a")
            self.assertEqual(denied.returncode, 2, denied.stderr)
            self.assertEqual(denied.stdout, "")
            path.write_bytes(raw_receipt+b" ")
            denied = run()
            self.assertEqual(denied.returncode, 2, denied.stderr)
            self.assertEqual(denied.stdout, "")
            self.assertEqual(origin.read_bytes(), raw)
