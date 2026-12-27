"""Offline replay of four explicitly pinned Khronos Box Textured files.

No downloads; no third-party model or image bytes are distributed here.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from examples.gltf_resource_manifest_review import review, review_glb
from examples.gltf_resource_replay import IMPORT_SCRIPT, png
from packreceipt.core import compare, scan

REVISION = "6927e3f720516e33929f0361d564a2c075f4b3d2"
FILES = {
    "glTF/BoxTextured.gltf": (3695, "1e9003a4a2a8822ff60da529357bd8e4dec4a59b1a479017993e7e2ad5fcebef"),
    "glTF/BoxTextured0.bin": (840, "2e8c0483fa6665c686ec345f89dcbb2a694a587442584d09f8a83a59633327bc"),
    "glTF/CesiumLogoFlat.png": (3750, "9c22b05c5b136d03c5621a8765e50a8322be6c35b9de53e9fe22685840d7f469"),
    "glTF-Binary/BoxTextured.glb": (5956, "b510eca2e2ef33f62f9ed57d6e7ce2d10ebb2bdebc4a8e59d347719ba81abdf4"),
}
MODEL = "BoxTextured.gltf"
BUFFER = "BoxTextured0.bin"
IMAGE = "CesiumLogoFlat.png"
BINARY = "BoxTextured.glb"


def load_pinned(root):
    loaded = {}
    for name, (size, digest) in FILES.items():
        with (root / name).open("rb") as stream:
            body = stream.read(size + 1)
        if len(body) != size or hashlib.sha256(body).hexdigest() != digest:
            raise ValueError("public source pin does not match")
        loaded[name] = body
    return loaded


def native_import(blender, script, model):
    process = subprocess.run(
        [blender, "-b", "--factory-startup", "--python", str(script), "--", str(model)],
        capture_output=True, text=True, timeout=60)
    reports = [line[7:] for line in process.stdout.splitlines() if line.startswith("RESULT:")]
    if process.returncode or len(reports) != 1:
        raise RuntimeError("native replay unavailable")
    report = json.loads(reports[0])
    if "exception" in report:
        return {"exception": report["exception"]}
    # Retain only counts and image availability, not model geometry or pixel samples.
    return {"status": report["status"],
            "meshes": [{"vertices": m["vertices"], "faces": m["faces"]} for m in report["meshes"]],
            "images": [{"size": im["size"], "has_data": im["has_data"]} for im in report["images"]]}


def replay(source, blender=None):
    loaded = load_pinned(source)
    with TemporaryDirectory(prefix="packreceipt-public-box-") as td:
        root = Path(td).resolve()
        names = (MODEL, BUFFER, IMAGE)
        cases = ("complete", "missing_image", "changed_image", "missing_buffer", "changed_buffer")
        for case in cases:
            folder = root / case
            folder.mkdir()
            for name in names:
                raw = loaded["glTF/" + name]
                if (case, name) in (("missing_image", IMAGE), ("missing_buffer", BUFFER)):
                    continue
                if (case, name) == ("changed_image", IMAGE):
                    raw = png((0, 0, 255))  # original plain PNG, not a modified trademark image
                if (case, name) == ("changed_buffer", BUFFER):
                    raw = bytes([raw[0] ^ 1]) + raw[1:]  # deliberate same-length corruption
                (folder / name).write_bytes(raw)
        approved = scan(root / "complete")
        result = {"revision": REVISION, "source_files": FILES, "cases": {}}
        if blender:
            script = root / "import.py"
            script.write_text(IMPORT_SCRIPT, encoding="utf-8")
            version = subprocess.run([blender, "--version"], check=True, capture_output=True,
                                     text=True, timeout=30)
            result["blender"] = version.stdout.splitlines()[0]
        for case in cases:
            folder = root / case
            row = review(loaded["glTF/" + MODEL], MODEL, approved, scan(folder))
            if blender:
                row["native_import"] = native_import(blender, script, folder / MODEL)
            result["cases"][case] = row

        packed = root / "packed"
        packed.mkdir()
        binary = packed / BINARY
        binary.write_bytes(loaded["glTF-Binary/" + BINARY])
        packed_receipt = scan(packed)
        with binary.open("rb") as stream:
            try:
                review_glb(stream, BINARY, packed_receipt, packed_receipt)
            except ValueError as error:
                if str(error) != "no direct linked resources":
                    raise
                packed_result = {"selected_review": "unavailable_no_direct_links",
                                 "whole_file_matches": compare(packed_receipt, scan(packed))["matches"]}
            else:
                raise RuntimeError("expected fully embedded control")
        if blender:
            packed_result["native_import"] = native_import(blender, script, binary)
        result["fully_embedded_glb"] = packed_result
        result["sources_unchanged"] = loaded == load_pinned(source)
        return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("box_textured_directory", type=Path)
    parser.add_argument("--blender")
    args = parser.parse_args()
    print(json.dumps(replay(args.box_textured_directory, args.blender), sort_keys=True, indent=2))
