"""Conservative Unicode caseless path-prefix review of a saved manifest."""

from collections import defaultdict
import unicodedata

from .core import validate_manifest


def canonical_caseless(component: str) -> str:
    return unicodedata.normalize("NFD", unicodedata.normalize("NFD", component).casefold())


def portability(manifest: dict) -> dict:
    validate_manifest(manifest)
    prefixes = defaultdict(dict)
    for item in manifest["files"]:
        parts = item["path"].split("/")
        folded = []
        for depth, part in enumerate(parts, 1):
            folded.append(canonical_caseless(part))
            path = "/".join(parts[:depth])
            kind = "file" if depth == len(parts) else "directory"
            prefixes[tuple(folded)][path] = kind
    collisions = []
    for group in prefixes.values():
        if len(group) < 2:
            continue
        entries = [{"path": path, "kind": kind} for path, kind in sorted(group.items())]
        kinds = set(group.values())
        collisions.append({"kind": "file_directory" if len(kinds) > 1 else
                           "file_alias" if "file" in kinds else "directory_alias",
                           "entries": entries})
    collisions.sort(key=lambda item: [entry["path"] for entry in item["entries"]])
    return {
        "schema": "packreceipt.portability.v1",
        "policy": "unicode_canonical_caseless_components",
        "unicode_version": unicodedata.unidata_version,
        "manifest_files": len(manifest["files"]),
        "collision_groups": len(collisions),
        "collisions": collisions,
    }
