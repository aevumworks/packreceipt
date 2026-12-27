"""Reconcile logical recovery, approved whole-group assembly, and ZIP delivery."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import zipfile

from packreceipt.core import compare, scan, validate_manifest

BATCH_REVISION = "d8616b81fa20af2b8d9e1655c7a9d694f08b2bb0"
BATCH_CORE_SHA256 = "134f8d57365b12a7dc1b07941fffa9118aec49eab79e809acd9b6f7799f0601b"
CASES = ("correct", "stale_before_freeze", "stale_after_freeze", "missing_after_freeze")
ARTIFACTS = ("a.json", "b.json", "b.bin")


def invoke(batch, *args):
    result = subprocess.run([sys.executable, "-B", str(batch / "batchreceipt.py"), *map(str, args)],
                            capture_output=True, text=True, timeout=30)
    return result.returncode, json.loads(result.stdout)


def copy_literal(src, dst):
    dst.write_bytes(src.read_bytes())


def assembly_manifest(original, recovered, plan, selected):
    """Compose the intended whole-group byte roster from reviewed quiet stages."""
    template = scan(original)
    a = {entry["path"]: entry for entry in template["files"]}
    b = {entry["path"]: entry for entry in scan(recovered)["files"]}
    rows = []
    for group in plan["inputs"]:
        source = b if group["id"] in selected else a
        rows.extend(source[artifact["path"]] for artifact in group["artifacts"])
    template["files"] = sorted(rows, key=lambda r: r["path"])
    template["label"] = "selected whole-group source bytes"
    return validate_manifest(template)


def replay(batch):
    batch = batch.resolve()
    with (batch / "batchreceipt.py").open("rb") as stream:
        core = stream.read(1024 * 1024 + 1)
    if hashlib.sha256(core).hexdigest() != BATCH_CORE_SHA256:
        raise ValueError("companion core does not match pinned source")
    with TemporaryDirectory(prefix="packreceipt-recovery-handoff-") as td:
        root = Path(td).resolve()
        plan = {"version": 1, "inputs": [
            {"id": "001", "artifacts": [{"path": "a.json", "kind": "json", "identity_key": "id"}]},
            {"id": "002", "artifacts": [
                {"path": "b.json", "kind": "json", "identity_key": "id"},
                {"path": "b.bin", "kind": "file", "expected_sha256": hashlib.sha256(b"OK").hexdigest()},
            ]},
        ]}
        contract = root / "contract.json"
        contract.write_text(json.dumps(plan), encoding="utf-8")
        pin = hashlib.sha256(contract.read_bytes()).hexdigest()
        original, recovered = root / "original", root / "recovered"
        producer = ("from pathlib import Path;import sys;p=Path(sys.argv[1]);"
                    "(p/'a.json').write_text('{\"id\":\"001\",\"note\":\"ok\"}');"
                    "(p/'b.json').write_text('{\"id\":\"002\",\"note\":\"old\"}');"
                    "(p/'b.bin').write_bytes(b'NO')")
        rc, first = invoke(batch, "--contract", contract, "--require-contract-sha256", pin,
                           "--stage", original, "--exact-stage", "--", sys.executable, "-c", producer, "{out}")
        if rc != 1 or first["retry_candidates"] != ["002"]:
            raise RuntimeError("unexpected original synthetic result")
        receipt = root / "first.json"
        receipt.write_text(json.dumps(first), encoding="utf-8")
        selected_contract = root / "selected.json"
        rc, selection = invoke(batch, "--select-retry-contract", "--contract", contract, "--receipt", receipt,
                               "--require-contract-sha256", pin, "--out", selected_contract)
        if rc or selection["selected_input_ids"] != ["002"] or selection["producer_executed"]:
            raise RuntimeError("unexpected candidate selection")
        # Explicit fictional second producer in a different directory.
        producer2 = ("from pathlib import Path;import sys;p=Path(sys.argv[1]);"
                     "(p/'b.json').write_text('{\"id\":\"002\",\"note\":\"new\"}');"
                     "(p/'b.bin').write_bytes(b'OK')")
        rc, _ = invoke(batch, "--contract", selected_contract, "--require-contract-sha256",
                       selection["selected_contract_sha256"], "--stage", recovered, "--exact-stage", "--",
                       sys.executable, "-c", producer2, "{out}")
        if rc:
            raise RuntimeError("fictional recovery failed")
        code, logical = invoke(batch, "--verify-recovery", "--contract", contract, "--receipt", receipt,
                               "--require-contract-sha256", pin, "--original-stage", original,
                               "--recovered-stage", recovered)
        if code or not logical["artifacts_match"]:
            raise RuntimeError("logical recovery failed")
        expected = assembly_manifest(original, recovered, plan, {"002"})
        originals = {folder.name: scan(folder)["files"] for folder in (original, recovered)}
        results = {}
        for case in CASES:
            stage = root / (case + "-assembly")
            stage.mkdir()
            for name in ARTIFACTS:
                source = original if name == "a.json" else recovered
                if name == "b.json" and case == "stale_before_freeze":
                    source = original
                copy_literal(source / name, stage / name)
            sender_exit, _ = invoke(batch, "--verify-stage", "--contract", contract,
                                    "--require-contract-sha256", pin, "--stage", stage)
            assembled = scan(stage)
            assembly_matches = compare(expected, assembled)["matches"]
            # The naive sender freezes whatever happened to be assembled.
            archive = root / (case + ".zip")
            with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED) as z:
                for name in ARTIFACTS:
                    if name == "b.bin" and case == "missing_after_freeze":
                        continue
                    source = original if name == "b.json" and case == "stale_after_freeze" else stage
                    z.write(source / name, name)
            delivered = root / (case + "-delivered")
            delivered.mkdir()
            with zipfile.ZipFile(archive) as z:
                crc_ok = z.testzip() is None
                # Only our authored exact simple filenames are extracted.
                for name in z.namelist():
                    if name not in ARTIFACTS:
                        raise RuntimeError("unexpected fictional ZIP path")
                    (delivered / name).write_bytes(z.read(name))
            received = scan(delivered)
            recipient_exit, _ = invoke(batch, "--verify-stage", "--contract", contract,
                                       "--require-contract-sha256", pin, "--stage", delivered)
            results[case] = {
                "logical_recovery_matches": True, "sender_semantic_exit": sender_exit,
                "assembly_matches_selected_sources": assembly_matches, "zip_crc_ok": crc_ok,
                "naive_frozen_assembly_matches_receiver": compare(assembled, received)["matches"],
                "selected_sources_match_receiver": compare(expected, received)["matches"],
                "recipient_semantic_exit": recipient_exit,
                "received_file_count": len(received["files"]),
            }
        return {"batchreceipt_revision": BATCH_REVISION, "batchreceipt_core_sha256": BATCH_CORE_SHA256, "cases": results,
                "source_stages_unchanged": originals == {folder.name: scan(folder)["files"]
                                                          for folder in (original, recovered)}}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--batchreceipt-root", type=Path, required=True)
    args = p.parse_args()
    print(json.dumps(replay(args.batchreceipt_root), sort_keys=True, indent=2))
