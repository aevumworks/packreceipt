"""Reconcile logical recovery, approved whole-group assembly, and ZIP delivery."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import zipfile

from packreceipt.core import SCHEMA, ReceiptError, compare, scan, validate_manifest

BATCH_REVISION = "b6b696203c744ae102febe0db727873be90f52ce"
BATCH_CORE_SHA256 = "68cc8d20999060ffab028eaceffb2281032ac7ce06cb16590a1d45311b32de58"
CASES = ("correct", "stale_before_freeze", "stale_after_freeze", "missing_after_freeze")
ARTIFACTS = ("a.json", "b.json", "b.bin")


def invoke(batch, *args):
    result = subprocess.run([sys.executable, "-I", "-S", "-B", str(batch / "batchreceipt.py"), *map(str, args)],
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



def manifest_from_recovery(logical, plan, selected, contract_pin, receipt_pin):
    """Project a trusted successful receipt into an independently scoped manifest."""
    if (not isinstance(logical, dict) or type(logical.get("version")) is not int or logical.get("version") != 1
            or logical.get("phase") != "recovery_verification"
            or logical.get("artifacts_match") is not True
            or logical.get("producer_executed") is not False
            or logical.get("stage_identities_stable") is not True
            or logical.get("unmatched_inputs") != []
            or logical.get("source_contract_sha256") != contract_pin
            or logical.get("receipt_sha256") != receipt_pin):
        raise ReceiptError("Expected a successful recovery receipt for the independently pinned inputs.")
    expected = {}
    if not isinstance(plan, dict) or type(plan.get("version")) is not int or plan["version"] != 1:
        raise ReceiptError("Expected a version 1 reviewed contract.")
    groups = plan.get("inputs")
    if not isinstance(groups, list) or not groups:
        raise ReceiptError("Expected reviewed input groups.")
    group_ids = set()
    for group in groups:
        if (not isinstance(group, dict) or not isinstance(group.get("id"), str)
                or not group["id"] or group["id"] in group_ids
                or not isinstance(group.get("artifacts"), list) or not group["artifacts"]):
            raise ReceiptError("Malformed or duplicate reviewed input group.")
        group_ids.add(group["id"])
    if not selected or not selected <= group_ids:
        raise ReceiptError("Expected a nonempty subset of reviewed input IDs.")
    for group in plan["inputs"]:
        stage = "recovered" if group["id"] in selected else "original"
        for artifact in group["artifacts"]:
            if not isinstance(artifact, dict) or not isinstance(artifact.get("path"), str):
                raise ReceiptError("Malformed reviewed artifact.")
            path = artifact["path"]
            if path in expected:
                raise ReceiptError("Duplicate path in reviewed plan.")
            expected[path] = (group["id"], stage)
    roster = logical.get("selected_byte_roster")
    if not isinstance(roster, list) or len(roster) != len(expected):
        raise ReceiptError("A complete selected-source byte roster is required.")
    rows = []
    seen = set()
    for row in roster:
        if not isinstance(row, dict) or not isinstance(row.get("path"), str):
            raise ReceiptError("Malformed roster row.")
        path = row["path"]
        if path in seen or expected.get(path) != (row.get("input_id"), row.get("source_stage")):
            raise ReceiptError("Roster does not match the independently reviewed input and source scope.")
        seen.add(path)
        rows.append({name: row.get(name) for name in ("path", "size", "sha256")})
    if seen != set(expected):
        raise ReceiptError("Roster membership differs from reviewed plan.")
    return validate_manifest({"schema": SCHEMA, "algorithm": "sha256",
                              "label": "selected whole-group source bytes",
                              "files": sorted(rows, key=lambda row: row["path"])})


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
                           "--stage", original, "--exact-stage", "--", sys.executable, "-I", "-S", "-c", producer, "{out}")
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
                       sys.executable, "-I", "-S", "-c", producer2, "{out}")
        if rc:
            raise RuntimeError("fictional recovery failed")
        code, logical = invoke(batch, "--verify-recovery", "--contract", contract, "--receipt", receipt,
                               "--require-contract-sha256", pin, "--original-stage", original,
                               "--recovered-stage", recovered, "--include-byte-roster")
        if code or not logical["artifacts_match"]:
            raise RuntimeError("logical recovery failed")
        expected = manifest_from_recovery(logical, plan, {"002"}, pin,
                                          hashlib.sha256(receipt.read_bytes()).hexdigest())
        independent = assembly_manifest(original, recovered, plan, {"002"})
        roster_matches = expected["files"] == independent["files"]
        logical_file = root / "logical.json"
        logical_file.write_bytes(json.dumps(logical, ensure_ascii=True).encode("utf-8"))
        projected = subprocess.run(
            [sys.executable, "-S", "-B", "-m", "examples.project_recovery_roster",
             "--contract", str(contract), "--require-contract-sha256", pin,
             "--require-initial-receipt-sha256", hashlib.sha256(receipt.read_bytes()).hexdigest(),
             "--recovery-receipt", str(logical_file),
             "--require-recovery-sha256", hashlib.sha256(logical_file.read_bytes()).hexdigest(),
             "--selected-id", "002"],
            cwd=Path(__file__).resolve().parents[1], capture_output=True, text=True, timeout=30)
        cli_matches = projected.returncode == 0 and json.loads(projected.stdout) == expected
        if not roster_matches or not cli_matches:
            raise RuntimeError("selected byte roster projection disagrees with independent stage scans")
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
                "receipt_roster_matches_independent_scans": roster_matches,
                "projection_cli_matches": cli_matches,
                "source_stages_unchanged": originals == {folder.name: scan(folder)["files"]
                                                          for folder in (original, recovered)}}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--batchreceipt-root", type=Path, required=True)
    args = p.parse_args()
    print(json.dumps(replay(args.batchreceipt_root), sort_keys=True, indent=2))
