"""Project a trusted, pinned logical recovery receipt into a PackReceipt manifest."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import sys

from examples.recovery_handoff_replay import manifest_from_recovery
from packreceipt.core import ReceiptError, unique_json_object

MAX_BYTES = 8 * 1024 * 1024


def pinned_json(path, pin):
    if not re.fullmatch(r"[0-9a-f]{64}", pin):
        raise ReceiptError("Expected a lowercase SHA-256 pin.")
    with path.open("rb") as stream:
        raw = stream.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES or hashlib.sha256(raw).hexdigest() != pin:
        raise ReceiptError("Input exceeds the byte budget or does not match the required pin.")
    def reject_constant(value):
        raise ReceiptError("Non-JSON numeric constant.")
    return json.loads(raw.decode("utf-8"), object_pairs_hook=unique_json_object,
                      parse_constant=reject_constant)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--contract", type=Path, required=True)
    parser.add_argument("--require-contract-sha256", required=True)
    parser.add_argument("--require-initial-receipt-sha256", required=True)
    parser.add_argument("--recovery-receipt", type=Path, required=True)
    parser.add_argument("--require-recovery-sha256", required=True)
    parser.add_argument("--selected-id", action="append", required=True,
                        help="Independently reviewed recovery input ID; repeat for each.")
    args = parser.parse_args(argv)
    try:
        if not re.fullmatch(r"[0-9a-f]{64}", args.require_initial_receipt_sha256):
            raise ReceiptError("Expected the previously recorded initial receipt SHA-256.")
        selected = set(args.selected_id)
        if len(selected) != len(args.selected_id):
            raise ReceiptError("Repeated selected input ID.")
        plan = pinned_json(args.contract, args.require_contract_sha256)
        logical = pinned_json(args.recovery_receipt, args.require_recovery_sha256)
        manifest = manifest_from_recovery(logical, plan, selected, args.require_contract_sha256,
                                          args.require_initial_receipt_sha256)
    except (OSError, ValueError, TypeError, KeyError, RecursionError) as exc:
        print(f"Recovery projection unavailable: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(manifest, ensure_ascii=True, sort_keys=True, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
