"""Review explicitly selected UTF-8 text differences without changing byte receipts."""
import argparse
import json
from pathlib import Path


def classify(before, after):
    for raw in (before,after):
        text=raw.decode("utf-8",errors="strict")
        if "\x00" in text:
            raise ValueError("NUL-containing text unsupported")
    same=before==after
    normalized=before.replace(b"\r\n",b"\n")==after.replace(b"\r\n",b"\n")
    return {"same_exact_bytes":same,"same_after_crlf_to_lf":normalized,
            "classification":"byte_identical" if same else "crlf_only" if normalized else "other_text_difference"}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("before",type=Path)
    p.add_argument("after",type=Path)
    args=p.parse_args()
    try:
        if not args.before.is_file() or not args.after.is_file():
            raise ValueError("expected two explicitly selected regular text files")
        result=classify(args.before.read_bytes(),args.after.read_bytes())
    except (OSError,UnicodeError,ValueError) as e:
        p.error(str(e))
    print(json.dumps(result,indent=2))
    return int(not result["same_after_crlf_to_lf"])


if __name__ == "__main__":
    raise SystemExit(main())
