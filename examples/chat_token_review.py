"""Compatibility entry point for local model-free observation and review."""
from packreceipt.chat_token_review import (
    MAX_BYTES, unique_pairs, digest, read_json, cases_checked, observe,
    indexed, review, main,
)

if __name__ == "__main__":
    raise SystemExit(main())
