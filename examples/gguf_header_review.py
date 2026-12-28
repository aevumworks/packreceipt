"""Compatibility entry point; GGUF review now ships in PackReceipt itself."""
from packreceipt.gguf_header_review import (
    QUANTS, Parser, inspect_bytes, inspect_file, inspect_stream, main,
)
if __name__ == "__main__":
    raise SystemExit(main())
