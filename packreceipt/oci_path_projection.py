"""Project one ordinary OCI TAR path through ordered lower-layer removals."""
import gzip
import hashlib
import io
import tarfile
from pathlib import Path

from .core import is_link
from .oci_platform_review import CONFIG, DIGEST, MANIFEST, read_descriptor, read_json
from .oci_layer_review import GZIP, entry, read_layer, MAX_TOTAL, MAX_LAYERS

MAX_TAR = 32 * 1024 * 1024
MAX_ENTRIES = 20000
MAX_FILE = 4 * 1024 * 1024


def path_parts(name):
    if not isinstance(name, str) or len(name) > 4096 or "\\" in name or "\x00" in name or name.startswith("/"):
        raise ValueError("unsupported TAR path")
    while name.startswith("./"):
        name = name[2:]
    name = name.rstrip("/")
    if name in ("", "."):
        return ()
    parts = tuple(name.split("/"))
    if any(p in ("", ".", "..") for p in parts):
        raise ValueError("ambiguous TAR path")
    return parts


def project_layer(tar_bytes, target):
    if not 0 < len(tar_bytes) <= MAX_TAR:
        raise ValueError("TAR budget")
    target = path_parts(target)
    if not target or any(x.startswith(".wh.") for x in target):
        raise ValueError("ordinary selected file path required")
    parents = {target[:i] for i in range(1, len(target))}
    erased = False
    supplied = None
    seen = set()
    with tarfile.open(fileobj=io.BytesIO(tar_bytes), mode="r:") as archive:
        for i, member in enumerate(archive):
            if i >= MAX_ENTRIES:
                raise ValueError("TAR member budget")
            name = path_parts(member.name)
            if not name:
                if not member.isdir():
                    raise ValueError("unsupported root member")
                continue
            parent, base = name[:-1], name[-1]
            if base.startswith(".wh."):
                # OCI whiteouts are empty ordinary files applied to lower
                # layers, never to same-layer entries.
                if not member.isreg() or member.size != 0:
                    raise ValueError("unsupported whiteout")
                if base == ".wh..wh..opq":
                    relevant = len(parent) < len(target) and target[:len(parent)] == parent
                else:
                    victim = parent + (base[4:],)
                    if not base[4:] or base[4:] in (".", "..") or base.startswith(".wh..wh."):
                        raise ValueError("invalid whiteout")
                    relevant = target[:len(victim)] == victim
                if relevant:
                    if name in seen:
                        raise ValueError("duplicate relevant declaration")
                    seen.add(name)
                    erased = True
                continue
            if name not in parents and name != target:
                # A descendant of a selected ordinary file proves a changed
                # path kind, outside the narrow file-only projection.
                if name[:len(target)] == target:
                    raise ValueError("selected path used as directory")
                continue
            if name in seen:
                raise ValueError("duplicate relevant declaration")
            seen.add(name)
            if name in parents:
                if not member.isdir():
                    raise ValueError("selected ancestor is not an ordinary directory")
                continue
            if not member.isreg() or member.sparse or not 0 <= member.size <= MAX_FILE:
                raise ValueError("selected nonordinary or unbounded file")
            stream = archive.extractfile(member)
            if stream is None:
                raise ValueError("selected file unavailable")
            data = stream.read(MAX_FILE+1)
            if len(data) != member.size:
                raise ValueError("selected file incomplete")
            supplied = {"sha256":hashlib.sha256(data).hexdigest(),"size":len(data),"mode":member.mode & 0o7777}
    return erased, supplied


def project(layers, target):
    """Input already digest-verified uncompressed regular TAR streams."""
    if not 1 <= len(layers) <= 64:
        raise ValueError("bounded layer roster")
    current = None
    observations = []
    for idx, raw in enumerate(layers):
        erased, supplied = project_layer(raw, target)
        if erased:
            current = None
        if supplied is not None:
            current = {**supplied,"layer":idx}
        observations.append({"index":idx,"lower_path_erased":erased,"selected_file_supplied":supplied is not None})
    return {"scope":"selected_ordinary_path_projection","present":current is not None,"file":current,
            "layers":observations,"tar_extracted":False,"image_executed":False}

def review(manifest_path, metadata, layer_dir, pin, path):
    """Verify each descriptor and DiffID on the exact interpreted bytes."""
    metadata, directory = Path(metadata), Path(layer_dir)
    for folder in (metadata, directory):
        if is_link(folder.lstat()) or not folder.is_dir():
            raise ValueError("ordinary directory required")
    manifest, actual, _ = read_json(manifest_path)
    if actual != pin or manifest.get("schemaVersion") != 2 or manifest.get("mediaType") not in MANIFEST:
        raise ValueError("unpinned or unsupported manifest")
    config = read_descriptor(metadata, manifest.get("config"), CONFIG)
    root, layers = config.get("rootfs"), manifest.get("layers")
    if not isinstance(root, dict) or root.get("type") != "layers":
        raise ValueError("unsupported rootfs")
    ids = root.get("diff_ids")
    if not isinstance(layers, list) or not isinstance(ids, list) or not 1 <= len(layers) == len(ids) <= MAX_LAYERS or any(not isinstance(i,str) or not DIGEST.fullmatch(i) for i in ids):
        raise ValueError("invalid layer/DiffID roster")
    specs = [entry(x) for x in layers]
    if sum(n for _,n in specs) > MAX_TOTAL:
        raise ValueError("compressed byte budget")
    total = 0
    captured = []
    for layer, (digest,size), expected in zip(layers,specs,ids):
        raw = read_layer(directory/(digest[7:]+".blob"),size)
        if "sha256:"+hashlib.sha256(raw).hexdigest() != digest:
            raise ValueError("transport digest mismatch")
        source = io.BytesIO(raw)
        with (gzip.GzipFile(fileobj=source) if layer["mediaType"] in GZIP else source) as stream:
            expanded = stream.read(MAX_TAR+1)
        total += len(expanded)
        if len(expanded)>MAX_TAR or total>128*1024*1024:
            raise ValueError("expanded projection budget")
        if "sha256:"+hashlib.sha256(expanded).hexdigest() != expected:
            raise ValueError("uncompressed digest mismatch")
        captured.append(expanded)
    result = project(captured,path)
    result["manifest_digest"] = actual
    return result


def add_arguments(parser):
    from .oci_layer_review import add_arguments as layer_arguments
    layer_arguments(parser)
    parser.add_argument("--path", required=True)
    expectation = parser.add_mutually_exclusive_group(required=True)
    expectation.add_argument("--expect-sha256")
    expectation.add_argument("--expect-absent", action="store_true")


def run_args(args):
    import json
    import re
    import sys
    import zlib
    try:
        if not args.expect_absent and not re.fullmatch(r"[0-9a-f]{64}", args.expect_sha256):
            raise ValueError("expected exact file digest")
        result = review(args.manifest,args.metadata,args.layers,args.require_manifest_digest,args.path)
        result["matched"] = (not result["present"] if args.expect_absent else
                             result["present"] and result["file"]["sha256"] == args.expect_sha256)
    except (OSError, ValueError, TypeError, EOFError, zlib.error, tarfile.TarError, RecursionError):
        print("Invalid, incomplete, unsupported or unpinned OCI path evidence.", file=sys.stderr)
        return 2
    print(json.dumps(result,sort_keys=True))
    return int(not result["matched"])
