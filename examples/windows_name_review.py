"""Manifest-only review of common Windows filename restrictions."""
import argparse
import json
import re
from pathlib import Path

from packreceipt.core import ReceiptError, load_manifest, validate_manifest

DEVICE = re.compile(r"(?:CON|PRN|AUX|NUL|COM[1-9¹²³]|LPT[1-9¹²³])",
                    re.IGNORECASE | re.ASCII)


def review(manifest):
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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    args = parser.parse_args()
    try:
        result = review(load_manifest(args.manifest))
        print(json.dumps(result, ensure_ascii=True, indent=2))
    except (OSError, ReceiptError) as exc:
        parser.error(str(exc))
    return int(bool(result["review_count"]))


if __name__ == "__main__":
    raise SystemExit(main())
