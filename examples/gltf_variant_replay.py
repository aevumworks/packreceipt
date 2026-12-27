"""Original three-swatch fixture, exercised by Blender's native variant operator."""
import argparse
import base64
import copy
import json
from pathlib import Path
import struct
import subprocess
import tempfile
import zlib

EXT = "KHR_materials_variants"
NAMES = ("midnight", "beach", "street")
COLORS = ((0, 0, 255), (255, 255, 0), (0, 255, 0))
APPROVED = {"default": "midnight.png", **{n: n + ".png" for n in NAMES}}


def png(rgb):
    def chunk(kind, payload):
        return (struct.pack(">I", len(payload)) + kind + payload +
                struct.pack(">I", zlib.crc32(kind + payload)))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0)) +
            chunk(b"IDAT", zlib.compress(b"\0" + bytes(rgb))) + chunk(b"IEND", b""))


def build():
    data = struct.pack("<15f", 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 1)
    return {
        "asset": {"version": "2.0"}, "extensionsUsed": [EXT],
        "extensions": {EXT: {"variants": [{"name": n} for n in NAMES]}},
        "buffers": [{"uri": "data:application/octet-stream;base64," +
                     base64.b64encode(data).decode("ascii"), "byteLength": len(data)}],
        "bufferViews": [{"buffer": 0, "byteLength": 36, "target": 34962},
                        {"buffer": 0, "byteOffset": 36, "byteLength": 24, "target": 34962}],
        "accessors": [{"bufferView": 0, "componentType": 5126, "count": 3,
                       "type": "VEC3", "min": [0, 0, 0], "max": [1, 1, 0]},
                      {"bufferView": 1, "componentType": 5126, "count": 3, "type": "VEC2"}],
        "images": [{"uri": n + ".png"} for n in NAMES],
        "textures": [{"source": i} for i in range(3)],
        "materials": [{"name": "swatch-" + n,
                       "pbrMetallicRoughness": {"baseColorTexture": {"index": i}}}
                      for i, n in enumerate(NAMES)],
        "meshes": [{"primitives": [{"attributes": {"POSITION": 0, "TEXCOORD_0": 1},
                                    "material": 0, "extensions": {EXT: {"mappings": [
                                        {"material": i, "variants": [i]} for i in range(3)]}}}]}],
        "nodes": [{"mesh": 0}], "scenes": [{"nodes": [0]}], "scene": 0,
    }


def controls():
    good = build()
    swapped, reindexed = copy.deepcopy(good), copy.deepcopy(good)
    mappings = swapped["meshes"][0]["primitives"][0]["extensions"][EXT]["mappings"]
    mappings[1]["material"], mappings[2]["material"] = mappings[2]["material"], mappings[1]["material"]
    variants = reindexed["extensions"][EXT]["variants"]
    variants[1], variants[2] = variants[2], variants[1]
    for mapping in reindexed["meshes"][0]["primitives"][0]["extensions"][EXT]["mappings"]:
        mapping["variants"] = [{0: 0, 1: 2, 2: 1}[i] for i in mapping["variants"]]
    return {"approved": good, "swapped": swapped, "reindexed": reindexed}


def graph(doc):
    """Resolve only this known fixture's one primitive/base-color texture graph."""
    prim = doc["meshes"][0]["primitives"][0]
    variants = doc["extensions"][EXT]["variants"]
    def image(index):
        tex = doc["materials"][index]["pbrMetallicRoughness"]["baseColorTexture"]["index"]
        return doc["images"][doc["textures"][tex]["source"]]["uri"]
    result = {"default": image(prim["material"])}
    for mapping in prim["extensions"][EXT]["mappings"]:
        for idx in mapping["variants"]:
            result[variants[idx]["name"]] = image(mapping["material"])
    return result


NATIVE = '''
import bpy, json, sys
from pathlib import Path
root = Path(sys.argv[-1])
results = {}
for case in ("approved", "swapped", "reindexed"):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    assert bpy.ops.import_scene.gltf(filepath=str(root / (case + ".gltf"))) == {"FINISHED"}
    obj = next(o for o in bpy.context.scene.objects if o.type == "MESH")
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    scene = bpy.data.scenes[0]
    def active():
        material = obj.material_slots[0].material
        bsdf = next(n for n in material.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
        node = bsdf.inputs["Base Color"].links[0].from_node
        image = node.image
        pixels = list(image.pixels[:3])
        assert image.has_data and tuple(image.size) == (1, 1), (image.filepath, image.size[:], pixels)
        return {"image": Path(bpy.path.abspath(image.filepath)).name,
                "rgb": [round(c) for c in pixels]}
    states = {"default": active()}
    for i, variant in enumerate(scene.gltf2_KHR_materials_variants_variants):
        scene.gltf2_active_variant = i
        assert bpy.ops.scene.gltf2_display_variant() == {"FINISHED"}
        states[variant.name] = active()
    assert bpy.ops.scene.gltf2_reset_to_original() == {"FINISHED"}
    results[case] = {"vertices": len(obj.data.vertices), "states": states,
                     "reset": active()}
print("VARIANTRESULT " + json.dumps({"blender": bpy.app.version_string,
                                   "cases": results}, sort_keys=True))
'''


def replay(blender=None):
    cases = controls()
    results = {case: {"resolved": graph(doc), "matches_approval": graph(doc) == APPROVED}
               for case, doc in cases.items()}
    assert [r["matches_approval"] for r in results.values()] == [True, False, True]
    if blender:
        with tempfile.TemporaryDirectory(prefix="variant-replay-") as tmp:
            root = Path(tmp)
            for name, color in zip(NAMES, COLORS):
                (root / (name + ".png")).write_bytes(png(color))
            for case, doc in cases.items():
                (root / (case + ".gltf")).write_text(json.dumps(doc), encoding="utf-8")
            script = root / "probe.py"
            script.write_text(NATIVE, encoding="utf-8")
            proc = subprocess.run([blender, "-b", "-t", "1", "--python-exit-code", "1",
                                   "--python", str(script), "--", str(root)],
                                  capture_output=True, text=True, check=True, timeout=90)
            native = json.loads(next(line.removeprefix("VARIANTRESULT ") for line in
                                     proc.stdout.splitlines() if line.startswith("VARIANTRESULT ")))
            colors = {n + ".png": [c // 255 for c in rgb] for n, rgb in zip(NAMES, COLORS)}
            for case, row in native["cases"].items():
                assert row["vertices"] == 3
                assert row["reset"] == row["states"]["default"]
                assert {k: v["image"] for k, v in row["states"].items()} == results[case]["resolved"]
                assert all(v["rgb"] == colors[v["image"]] for v in row["states"].values())
            return {"graph": results, "native": native}
    return {"graph": results}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--blender", help="Path to Blender for native material selection")
    args = parser.parse_args()
    print(json.dumps(replay(args.blender), indent=2, sort_keys=True))
