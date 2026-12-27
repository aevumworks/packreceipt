"""Compatibility wrapper for the packaged npm export receipt."""
from pathlib import Path
import sys

if not __package__:
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from packreceipt.npm_export_review import ABSENT, choose, export_map, inspect, relative, bounded, LIMIT, main

if __name__=="__main__":raise SystemExit(main())
