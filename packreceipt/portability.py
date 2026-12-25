"""Conservative Unicode caseless path-prefix review of a saved manifest."""

from collections import defaultdict
import re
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


DEVICE = re.compile(r"(?:CON|PRN|AUX|NUL|COM[1-9¹²³]|LPT[1-9¹²³])",
                    re.IGNORECASE | re.ASCII)


def windows_names(manifest: dict) -> dict:
    validate_manifest(manifest)
    findings = {}
    for entry in manifest["files"]:
        parts = entry["path"].split("/")
        for i, part in enumerate(parts):
            reasons = []
            if any(c in '<>:"|?*' or ord(c) < 32 for c in part):
                reasons.append("reserved_character")
            if part.startswith(" ") or part.endswith((" ", ".")):
                reasons.append("boundary_space_or_period")
            if DEVICE.fullmatch(part.split(".", 1)[0].rstrip(" ")):
                reasons.append("device_name")
            if reasons:
                findings["/".join(parts[:i + 1])] = reasons
    return {"policy": "common_windows_component_rules_v1",
            "files": len(manifest["files"]),
            "review_count": len(findings),
            "findings": [{"path": p, "reasons": findings[p]} for p in sorted(findings)]}
