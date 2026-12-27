"""Build original tiny glTF packages and compare approved resource receipts."""
import argparse
import copy
import json
from pathlib import Path
import struct
import subprocess
from tempfile import TemporaryDirectory
import zlib

from examples.gltf_resource_manifest_review import review, review_glb
from packreceipt.core import scan

CASES = ("complete", "missing_image", "replaced_image", "missing_buffer", "replaced_buffer")
GLB_CASES = ("complete", "missing_image", "replaced_image", "replaced_bin")
DOCUMENT = {
    "asset": {"version": "2.0"}, "scene": 0, "scenes": [{"nodes": [0]}],
    "nodes": [{"mesh": 0}], "meshes": [{"primitives": [
        {"attributes": {"POSITION": 0, "TEXCOORD_0": 1}, "material": 0}
    ]}],
    "buffers": [{"uri": "mesh%20data.bin", "byteLength": 60}],
    "bufferViews": [{"buffer": 0, "byteOffset": 0, "byteLength": 36, "target": 34962},
                    {"buffer": 0, "byteOffset": 36, "byteLength": 24, "target": 34962}],
    "accessors": [{"bufferView": 0, "componentType": 5126, "count": 3, "type": "VEC3",
                   "min": [0, 0, 0], "max": [1, 1, 0]},
                  {"bufferView": 1, "componentType": 5126, "count": 3, "type": "VEC2"}],
    "images": [{"uri": "tex%20blue.png"}], "textures": [{"source": 0}],
    "materials": [{"pbrMetallicRoughness": {
        "baseColorTexture": {"index": 0}, "metallicFactor": 0, "roughnessFactor": 1
    }}],
}
IMPORT_SCRIPT = """
import bpy, json, sys
bpy.ops.wm.read_factory_settings(use_empty=True)
try:
    status = sorted(bpy.ops.import_scene.gltf(filepath=sys.argv[-1]))
    meshes = [o for o in bpy.data.objects if o.type == "MESH"]
    images = [im for im in bpy.data.images if im.type == "IMAGE"]
    report = {
        "status": status,
        "meshes": [{"vertices": len(o.data.vertices), "faces": len(o.data.polygons),
                    "positions": [[round(c, 4) for c in v.co] for v in o.data.vertices]} for o in meshes],
        "images": [{"size": list(im.size), "has_data": im.has_data,
                    "pixel": list(im.pixels[:4]) if im.has_data else None} for im in images],
    }
except Exception as error:
    report = {"exception": type(error).__name__}
print("RESULT:" + json.dumps(report, sort_keys=True))
"""


def png(color):
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    pixels = (b"\0" + bytes(color) * 2) * 2
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 2, 2, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(pixels)) + chunk(b"IEND", b""))


def fixtures(root):
    raw = json.dumps(DOCUMENT, sort_keys=True).encode()
    for name in CASES:
        d = root / name
        d.mkdir()
        (d / "model.gltf").write_bytes(raw)
        if name != "missing_buffer":
            x = 0.5 if name == "replaced_buffer" else 0
            (d / "mesh data.bin").write_bytes(struct.pack(
                "<15f", x, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 1))
        if name != "missing_image":
            color = (255, 0, 0) if name == "replaced_image" else (0, 0, 255)
            (d / "tex blue.png").write_bytes(png(color))
    return raw


def glb_bytes(document, binary=None):
    raw = json.dumps(document, sort_keys=True).encode()
    raw += b" " * (-len(raw) % 4)
    chunks = struct.pack("<I4s", len(raw), b"JSON") + raw
    if binary is not None:
        binary += b"\0" * (-len(binary) % 4)
        chunks += struct.pack("<I4s", len(binary), b"BIN\0") + binary
    return struct.pack("<4sII", b"glTF", 2, len(chunks) + 12) + chunks


def glb_fixtures(root):
    document = copy.deepcopy(DOCUMENT)
    document["buffers"][0].pop("uri")
    for name in GLB_CASES:
        d = root / name
        d.mkdir()
        x = 0.5 if name == "replaced_bin" else 0
        binary = struct.pack("<15f", x, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 1)
        (d / "model.glb").write_bytes(glb_bytes(document, binary))
        if name != "missing_image":
            color = (255, 0, 0) if name == "replaced_image" else (0, 0, 255)
            (d / "tex blue.png").write_bytes(png(color))


def replay(blender=None, *, binary=False):
    with TemporaryDirectory(prefix="packreceipt-gltf-") as temp:
        root = Path(temp).resolve()
        if binary:
            glb_fixtures(root)
        else:
            raw = fixtures(root)
        filename = "model.glb" if binary else "model.gltf"
        approved = scan(root / "complete")
        output = {"cases": {}}
        if blender:
            script = root / "import.py"
            script.write_text(IMPORT_SCRIPT, encoding="utf-8")
            version = subprocess.run([blender, "--version"], capture_output=True,
                                     text=True, check=True, timeout=30)
            output["blender"] = version.stdout.splitlines()[0]
        for name in GLB_CASES if binary else CASES:
            d = root / name
            if binary:
                with (root / "complete" / filename).open("rb") as source:
                    result = review_glb(source, filename, approved, scan(d))
            else:
                result = review(raw, filename, approved, scan(d))
            if blender:
                process = subprocess.run(
                    [blender, "-b", "--factory-startup", "--python", str(script), "--", str(d / filename)],
                    capture_output=True, text=True, timeout=60)
                reports = [line[7:] for line in process.stdout.splitlines() if line.startswith("RESULT:")]
                if process.returncode != 0 or len(reports) != 1:
                    raise RuntimeError("native replay unavailable")
                result["native_import"] = json.loads(reports[0])
            output["cases"][name] = result
        return output


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--blender", help="optional explicit Blender executable for original synthetic fixtures")
    p.add_argument("--glb", action="store_true")
    args = p.parse_args()
    print(json.dumps(replay(args.blender, binary=args.glb), indent=2, sort_keys=True))
