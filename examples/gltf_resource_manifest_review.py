"""Review direct local glTF 2.0 buffers/images against pinned receipt metadata.

No resource URI is opened or fetched. Not a glTF validator or sandbox.
"""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import sys

from examples.svg_image_manifest_review import local_path
from packreceipt.core import load_manifest, validate_manifest, validate_path

MAX_GLTF = 1024 * 1024


def unique_object(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError("duplicate JSON member")
        obj[key] = value
    return obj


def invalid_constant(value):
    raise ValueError("non-JSON constant")


def direct_resources(raw, gltf_path):
    if len(raw) > MAX_GLTF:
        raise ValueError("glTF byte budget exceeded")
    document = json.loads(raw.decode("utf-8"), object_pairs_hook=unique_object,
                          parse_constant=invalid_constant)
    if (not isinstance(document, dict) or not isinstance(document.get("asset"), dict)
            or document["asset"].get("version") != "2.0"):
        raise ValueError("only glTF 2.0 JSON is supported")
    # This bounded core-format review cannot cover extension-defined resources.
    pending = [(document, 1)]
    while pending:
        value, depth = pending.pop()
        if depth > 64:
            raise ValueError("glTF nesting budget exceeded")
        if isinstance(value, dict):
            if any(key in value for key in ("extensions", "extensionsUsed", "extensionsRequired")):
                raise ValueError("extension declarations unsupported")
            pending.extend((v, depth + 1) for v in value.values())
        elif isinstance(value, list):
            pending.extend((v, depth + 1) for v in value)

    parent = PurePosixPath(validate_path(gltf_path)).parent
    buffers, images = set(), set()
    embedded = {"buffer_data_uri": 0, "image_data_uri": 0, "image_buffer_view": 0}

    for category, destination, data_prefixes, counter in (
        ("buffers", buffers, ("data:application/octet-stream;base64,",
                              "data:application/gltf-buffer;base64,"), "buffer_data_uri"),
        ("images", images, ("data:image/png;base64,", "data:image/jpeg;base64,"), "image_data_uri"),
    ):
        entries = document.get(category, [])
        if not isinstance(entries, list):
            raise ValueError("expected resource array")
        for entry in entries:
            if not isinstance(entry, dict):
                raise ValueError("expected resource object")
            if category == "images" and "bufferView" in entry:
                if "uri" in entry or type(entry["bufferView"]) is not int or entry["bufferView"] < 0:
                    raise ValueError("ambiguous image resource declaration")
                embedded["image_buffer_view"] += 1
                continue
            uri = entry.get("uri")
            if not isinstance(uri, str) or not uri:
                raise ValueError("explicit resource URI required for JSON glTF")
            if uri.startswith(data_prefixes):
                embedded[counter] += 1
                continue
            destination.add(validate_path((parent / local_path(uri)).as_posix()))

    if not buffers and not images:
        raise ValueError("no direct linked resources")
    return sorted(buffers), sorted(images), embedded


def review(raw, gltf_path, approved, received):
    expected = {f["path"]: f for f in validate_manifest(approved)["files"]}
    actual = {f["path"]: f for f in validate_manifest(received)["files"]}
    gltf_path = validate_path(gltf_path)
    source = expected.get(gltf_path)
    if not source or (source["size"], source["sha256"]) != (len(raw), hashlib.sha256(raw).hexdigest()):
        raise ValueError("provided glTF is not the approved document")
    buffers, images, embedded = direct_resources(raw, gltf_path)
    needed = sorted({gltf_path, *buffers, *images})
    if any(name not in expected for name in needed):
        raise ValueError("approved receipt omits direct resources")
    files = {}
    for name in needed:
        old, new = expected[name], actual.get(name)
        if new is None:
            files[name] = "missing"
        elif (old["size"], old["sha256"]) != (new["size"], new["sha256"]):
            files[name] = "changed"
        else:
            files[name] = "matched"
    return {"matches": all(value == "matched" for value in files.values()),
            "gltf": gltf_path, "direct_buffers": buffers, "direct_images": images,
            "embedded_declarations": embedded, "files": files}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("approved_gltf", type=Path)
    parser.add_argument("gltf_path")
    parser.add_argument("approved_manifest", type=Path)
    parser.add_argument("received_manifest", type=Path)
    parser.add_argument("--approved-manifest-sha256", required=True)
    args = parser.parse_args(argv)
    try:
        with args.approved_gltf.open("rb") as stream:
            raw = stream.read(MAX_GLTF + 1)
        result = review(raw, args.gltf_path,
                        load_manifest(args.approved_manifest, expected_sha256=args.approved_manifest_sha256),
                        load_manifest(args.received_manifest))
    except (OSError, ValueError, RecursionError) as exc:
        print(f"review unavailable: {type(exc).__name__}", file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0 if result["matches"] else 1


if __name__ == "__main__":
    sys.exit(main())
