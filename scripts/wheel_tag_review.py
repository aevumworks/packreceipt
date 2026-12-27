"""Compatibility entry point; implementation ships in the PackReceipt package."""
from pathlib import Path
import sys

if not __package__:
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from packreceipt.wheel_tag_review import expand, filename_tags, metadata_tags, review_archive, review, main

if __name__ == "__main__":raise SystemExit(main())
