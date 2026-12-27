"""Compatibility entry point; implementation ships in PackReceipt."""
from pathlib import Path
import sys

if not __package__:
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from packreceipt.gltf_triangle_review import inspect, review, main

if __name__=="__main__":raise SystemExit(main())
