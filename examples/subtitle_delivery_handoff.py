"""Three independent delivery gates for a fictional localized subtitle batch."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

from examples.recovery_handoff_replay import BATCH_CORE_SHA256, BATCH_REVISION, invoke
from packreceipt.core import compare, scan

CADENCE_REVISION = "f03dd62f4386b56113173db81375880883837981"
CADENCE_FILES = {
    "subtitle_script_batch_receipt.py": "770289232855a203d82e1cfb22312664d82efb4323b9c6c994934ec607a97b74",
    "subtitle_script_receipt.py": "d75d3e099179569e465cfb0cd7b0cc8150934ca83c5b2033d5c67deed6d2a5f3",
    "subtitle_role_receipt.py": "aa45adb3ba76040d0463890770e98e35f4a275ba8129ed70e5cf5c1b09201a54",
    "subtitle_receipt.py": "537b8f04d670752aceb3fcd0900ae1c3b0ae547552f2e1a1ad78fba72a166647",
    "ffprobe_timestamps.py": "18b97b0e49af524821125bb2365329c34589289baf9809f1437afa65bb355ee2",
}
NAMES = ("episode-a", "episode-b")


def checked_pin(path, expected):
    with path.open("rb") as stream:
        raw = stream.read(1024 * 1024 + 1)
    if len(raw) > 1024 * 1024 or hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError("companion source does not match pinned bytes")


def process(*args):
    return subprocess.check_output(list(map(str, args)), timeout=30, text=True, encoding="utf-8")


def replay(batch, cadence):
    batch, cadence = batch.resolve(), cadence.resolve()
    checked_pin(batch / "batchreceipt.py", BATCH_CORE_SHA256)
    for file, expected in CADENCE_FILES.items():
        checked_pin(cadence / file, expected)
    with TemporaryDirectory(prefix="subtitle-delivery-") as tmp:
        root = Path(tmp).resolve()
        refs = root / "approved"
        refs.mkdir()
        source = root / "correct"
        source.mkdir()
        for episode, words in zip(NAMES, (("请打开灯。", "請打開燈。"), ("请关上窗。", "請關上窗。"))):
            folder = refs / episode
            folder.mkdir()
            paths = [folder / "hans.srt", folder / "hant.srt"]
            for p, word in zip(paths, words):
                p.write_text(f"1\n00:00:00,000 --> 00:00:01,000\n{word}\n\n", encoding="utf-8")
            (folder / "contract.json").write_text(json.dumps([
                {"srt": p.name, "language": label, "default": i == 0, "forced": False}
                for i, (p, label) in enumerate(zip(paths, ("zh-Hans", "zh-Hant")))]), encoding="utf-8")
        def mux(episode, out, order=(0, 1), labels=("zh-Hans", "zh-Hant")):
            paths = [refs / episode / "hans.srt", refs / episode / "hant.srt"]
            args = ["mkvmerge", "-q", "-o", out]
            for i in order:
                args += ["--language", "0:" + labels[i], "--default-track-flag", "0:" + str(int(i == 0)), paths[i]]
            process(*args)
        for episode in NAMES:
            mux(episode, source / (episode + ".mkv"))
        swapped, reordered, legacy = (root / (n + ".mkv") for n in ("swapped", "reordered", "legacy"))
        mux("episode-b", swapped, labels=("zh-Hant", "zh-Hans"))
        mux("episode-b", reordered, order=(1, 0))
        process("ffmpeg", "-v", "error", "-i", source / "episode-b.mkv", "-map", "0:s", "-c",
                "copy", "-default_mode", "passthrough", legacy)
        contract = root / "inventory.json"
        contract.write_text(json.dumps({"version": 1, "inputs": [
            {"id": i, "artifacts": [{"path": i + ".mkv", "kind": "nonempty"}]} for i in NAMES
        ]}), encoding="utf-8")
        pin = hashlib.sha256(contract.read_bytes()).hexdigest()
        def review(stage):
            inventory_exit, _ = invoke(batch, "--verify-stage", "--contract", contract,
                                       "--require-contract-sha256", pin, "--stage", stage)
            manifest = root / "subtitle-plan.json"  # outside every delivery stage
            manifest.write_text(json.dumps([{"id": i, "contract": str(refs / i / "contract.json"),
                                            "candidate": str(stage / (i + ".mkv"))} for i in NAMES]), encoding="utf-8")
            result = subprocess.run([sys.executable, "-E", "-S", "-B", str(cadence / "subtitle_script_batch_receipt.py"),
                                     str(manifest)], capture_output=True, text=True, timeout=60)
            script = json.loads(result.stdout)
            return {"inventory_exit": inventory_exit, "script_exit": result.returncode,
                    "script_ids": script["input_ids_by_status"]}
        original_before = scan(source)["files"]
        source_review = review(source)
        if source_review["inventory_exit"] or source_review["script_exit"]:
            raise RuntimeError("independent approved example did not pass")
        approved_bytes = scan(source)
        cases = {}
        for name, before, after in (
                ("correct", None, None),
                ("swapped_before_freeze", swapped, None),
                ("legacy_before_freeze", legacy, None),
                ("swapped_after_freeze", None, swapped),
                ("reordered_after_freeze", None, reordered),
                ("missing_after_freeze", None, "missing")):
            sender, receiver = root / (name + "-sender"), root / (name + "-receiver")
            shutil.copytree(source, sender)
            if before is not None:
                shutil.copyfile(before, sender / "episode-b.mkv")
            sender_review = review(sender)
            naive = scan(sender)  # counterfactual: freeze even a failed semantic stage
            shutil.copytree(sender, receiver)
            if after == "missing":
                (receiver / "episode-b.mkv").unlink()
            elif after is not None:
                shutil.copyfile(after, receiver / "episode-b.mkv")
            receiver_review = review(receiver)
            delivered = scan(receiver)
            naive_match = compare(naive, delivered)["matches"]
            approved_match = compare(approved_bytes, delivered)["matches"]
            cases[name] = {"sender": sender_review, "receiver": receiver_review,
                           "naive_frozen_bytes_match": naive_match,
                           "approved_bytes_match": approved_match,
                           "all_gates_match": approved_match and not any(
                               row[k] for row in (sender_review, receiver_review)
                               for k in ("inventory_exit", "script_exit"))}
        if [name for name, row in cases.items() if row["all_gates_match"]] != ["correct"]:
            raise RuntimeError("unexpected native delivery acceptance matrix")
        return {"batchreceipt_revision": BATCH_REVISION, "cadencewitness_revision": CADENCE_REVISION,
                "mkvmerge": process("mkvmerge", "--version").strip(),
                "ffmpeg": process("ffmpeg", "-version").splitlines()[0],
                "cases": cases, "approved_source_unchanged": original_before == scan(source)["files"]}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--batchreceipt-root", type=Path, required=True)
    p.add_argument("--cadencewitness-root", type=Path, required=True)
    a = p.parse_args()
    print(json.dumps(replay(a.batchreceipt_root, a.cadencewitness_root), sort_keys=True, indent=2))
