"""Backward-compatible source example for the packaged overflow-window review."""
import argparse
from packreceipt.overflow_window_review import add_arguments,run_review,observe,compare

def main():
    p=argparse.ArgumentParser(description=__doc__);add_arguments(p)
    return run_review(p.parse_args())

if __name__=="__main__":raise SystemExit(main())
