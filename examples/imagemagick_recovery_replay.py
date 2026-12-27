"""Run real ImageMagick conversions, retain selected source bytes, review delivery."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from examples.recovery_handoff_replay import BATCH_CORE_SHA256, BATCH_REVISION, invoke, manifest_from_recovery
from packreceipt.core import compare, scan

HEADER = b"P6\n32 32\n255\n"
RGB = {"a": bytes((255, 0, 0)), "b": bytes((0, 0, 255))}


def ppm(rgb):
    return HEADER + rgb * (32 * 32)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


PRODUCER = """
import json
from pathlib import Path
import subprocess
import sys
stage, tool, inputs, note, *ids = sys.argv[1:]
stage, inputs = Path(stage), Path(inputs)
for ident in ids:
    native = subprocess.run(
        [tool, "ppm:" + str(inputs / (ident + ".ppm")), "-negate", "-strip",
         "-depth", "8", str(stage / (ident + ".ppm"))],
        capture_output=True, timeout=20)
    (stage / (ident + ".json")).write_text(
        json.dumps({"id": ident, "native_exit": native.returncode, "note": note}),
        encoding="utf-8")
    # Deliberately no failure propagation, modelling a wrapper bug.
"""


def replay(batch, magick):
    batch, magick = batch.resolve(), magick.resolve()
    with (batch / "batchreceipt.py").open("rb") as stream:
        core = stream.read(1024 * 1024 + 1)
    if digest(core) != BATCH_CORE_SHA256:
        raise ValueError("companion core does not match pinned source")
    version = subprocess.run([str(magick), "-version"], capture_output=True, text=True,
                             timeout=10, check=True).stdout.splitlines()[0]
    if not version.startswith("Version: ImageMagick"):
        raise ValueError("expected an ImageMagick executable")
    with TemporaryDirectory(prefix="native-image-recovery-") as tmp:
        root = Path(tmp).resolve()
        supplied, corrected = root / "supplied", root / "corrected"
        supplied.mkdir()
        corrected.mkdir()
        (supplied / "a.ppm").write_bytes(ppm(RGB["a"]))
        (supplied / "b.ppm").write_bytes(b"not a PPM image")
        (corrected / "b.ppm").write_bytes(ppm(RGB["b"]))
        expected_pixels = {i: ppm(bytes(255-c for c in color)) for i, color in RGB.items()}
        plan = {"version": 1, "inputs": [
            {"id": i, "artifacts": [
                {"path": i+".json", "kind": "json", "identity_key": "id"},
                {"path": i+".ppm", "kind": "file", "expected_sha256": digest(expected_pixels[i])},
            ]} for i in ("a", "b")]}
        contract = root / "contract.json"
        contract.write_bytes(json.dumps(plan).encode("utf-8"))
        pin = digest(contract.read_bytes())
        old, new = root / "original", root / "recovered"
        def launch(plan_path, plan_pin, stage, inputs, note, *ids):
            return invoke(batch, "--contract", plan_path, "--require-contract-sha256", plan_pin,
                          "--stage", stage, "--exact-stage", "--", sys.executable, "-I", "-S",
                          "-c", PRODUCER, "{out}", magick, inputs, note, *ids)
        rc, first = launch(contract, pin, old, supplied, "first", "a", "b")
        exits = {i: json.loads((old / (i+".json")).read_bytes())["native_exit"] for i in ("a", "b")}
        if (rc != 1 or first["producer_exit"] != 0 or first["retry_candidates"] != ["b"]
                or exits["a"] != 0 or exits["b"] == 0):
            raise RuntimeError("unexpected real initial image batch behavior")
        original_at_first_receipt = scan(old)["files"]
        receipt = root / "first.json"
        receipt.write_bytes(json.dumps(first).encode("utf-8"))
        selected_file = root / "selected.json"
        select_exit, selected = invoke(batch, "--select-retry-contract", "--contract", contract,
                                       "--receipt", receipt, "--require-contract-sha256", pin,
                                       "--out", selected_file)
        if select_exit or selected["selected_input_ids"] != ["b"] or selected["producer_executed"]:
            raise RuntimeError("unexpected selection")
        second_exit, second = launch(selected_file, selected["selected_contract_sha256"], new,
                                     corrected, "corrected-source", "b")
        native_recovered = json.loads((new / "b.json").read_bytes())["native_exit"]
        if second_exit or second["producer_exit"] or native_recovered:
            raise RuntimeError("unexpected real recovered conversion")
        recovery_exit, recovered = invoke(batch, "--verify-recovery", "--contract", contract,
                                         "--receipt", receipt, "--require-contract-sha256", pin,
                                         "--original-stage", old, "--recovered-stage", new,
                                         "--include-byte-roster")
        if recovery_exit:
            raise RuntimeError("logical recovery failed")
        expected = manifest_from_recovery(recovered, plan, {"b"}, pin, digest(receipt.read_bytes()))
        old_before, new_before = scan(old)["files"], scan(new)["files"]
        if old_before != original_at_first_receipt:
            raise RuntimeError("first output stage changed during recovery")
        outcomes = {}
        for mode in ("correct", "stale_note", "wrong_pixels"):
            dest = root / mode
            dest.mkdir()
            for i, stage in (("a", old), ("b", new)):
                for suffix in (".json", ".ppm"):
                    (dest / (i+suffix)).write_bytes((stage / (i+suffix)).read_bytes())
            if mode == "stale_note":
                (dest / "b.json").write_bytes((old / "b.json").read_bytes())
            if mode == "wrong_pixels":
                (dest / "b.ppm").write_bytes(expected_pixels["a"])
            semantic_exit, _ = invoke(batch, "--verify-stage", "--contract", contract,
                                      "--require-contract-sha256", pin, "--stage", dest)
            outcomes[mode] = {"semantic_exit": semantic_exit,
                              "matches_selected_source_bytes": compare(expected, scan(dest))["matches"]}
        return {"imagemagick": version, "batchreceipt_revision": BATCH_REVISION,
                "first": {"native_success": {i: exits[i] == 0 for i in exits},
                          "wrapper_exit": first["producer_exit"], "receipt_exit": rc,
                          "retry_candidates": first["retry_candidates"]},
                "recovery": {"native_success": native_recovered == 0,
                             "receipt_exit": recovery_exit, "selected_ids": selected["selected_input_ids"]},
                "outcomes": outcomes,
                "original_stages_unchanged": old_before == scan(old)["files"] and new_before == scan(new)["files"],
                "supplied_input_unchanged": (supplied / "b.ppm").read_bytes() == b"not a PPM image"}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--batchreceipt-root", type=Path, required=True)
    p.add_argument("--imagemagick", type=Path, required=True)
    args = p.parse_args()
    print(json.dumps(replay(args.batchreceipt_root, args.imagemagick), sort_keys=True, indent=2))
