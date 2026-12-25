"""Manifest-only review of common Windows filename restrictions."""
import argparse
import json
from pathlib import Path

from packreceipt.core import ReceiptError, load_manifest

from packreceipt.portability import windows_names as review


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
