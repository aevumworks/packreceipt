"""Local chat-template token receipt. Never runs a model or downloads files."""
import argparse
import hashlib
import json
import sys
from pathlib import Path
from .generation_stop_review import read_config

MAX_BYTES = 8 * 1024 * 1024


def unique_pairs(pairs):
    result = {}
    for k, v in pairs:
        if k in result:
            raise ValueError("duplicate JSON member")
        result[k] = v
    return result


def digest(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, separators=(",", ":"),
        sort_keys=True).encode()).hexdigest()


def read_json(path):
    # Use the stable-file, bounded, nonfinite/duplicate-member rejecting reader.
    return read_config(path)


def cases_checked(cases):
    if not isinstance(cases, list) or not 1 <= len(cases) <= 100:
        raise ValueError("expected 1–100 chat fixtures")
    ids = set()
    for case in cases:
        if not isinstance(case, dict) or set(case) != {"id", "messages", "add_generation_prompt", "enable_thinking"}:
            raise ValueError("invalid case")
        name = case["id"]
        if not isinstance(name, str) or not name or len(name) > 100 or name in ids:
            raise ValueError("invalid or duplicate case identity")
        ids.add(name)
        if any(type(case[k]) is not bool for k in ("add_generation_prompt", "enable_thinking")):
            raise ValueError("explicit boolean settings required")
        messages = case["messages"]
        if not isinstance(messages, list) or not 1 <= len(messages) <= 64:
            raise ValueError("invalid chat message list")
        for m in messages:
            if (not isinstance(m, dict) or set(m) != {"role", "content"}
                    or m["role"] not in ("system", "user", "assistant")
                    or not isinstance(m["content"], str) or len(m["content"]) > 10000):
                raise ValueError("expected bounded text message")
    return cases


def observe(tokenizer, cases, *, template=None):
    results = []
    for c in cases_checked(cases):
        options = {"add_generation_prompt": c["add_generation_prompt"],
                   "enable_thinking": c["enable_thinking"]}
        if template is not None:
            options["chat_template"] = template
        rendered = tokenizer.apply_chat_template(c["messages"], tokenize=False, **options)
        ids = tokenizer.apply_chat_template(c["messages"], tokenize=True, **options)
        if (not isinstance(ids, list) or any(type(x) is not int or x < 0 for x in ids)
                or len(ids) > 100000 or not isinstance(rendered, str)):
            raise ValueError("invalid or oversized tokenizer response")
        if tokenizer.encode(rendered, add_special_tokens=False) != ids:
            raise ValueError("render/encode paths disagree")
        results.append({"id": c["id"], "case_sha256": digest(c),
            "rendered_sha256": hashlib.sha256(rendered.encode()).hexdigest(),
            "token_ids_sha256": digest(ids), "token_count": len(ids)})
    return {"schema": "packreceipt.chat-token.v1", "cases": results}


def indexed(report):
    if (not isinstance(report, dict) or set(report) != {"schema", "cases"}
            or report["schema"] != "packreceipt.chat-token.v1"
            or not isinstance(report["cases"], list) or not 1 <= len(report["cases"]) <= 100):
        raise ValueError("invalid receipt")
    result = {}
    for row in report["cases"]:
        if (not isinstance(row, dict) or set(row) != {"id", "case_sha256", "rendered_sha256", "token_ids_sha256", "token_count"}
                or not isinstance(row["id"], str) or not row["id"] or row["id"] in result
                or type(row["token_count"]) is not int or not 0 <= row["token_count"] <= 100000
                or any(not isinstance(row[k], str) or len(row[k]) != 64 or
                       any(c not in "0123456789abcdef" for c in row[k])
                       for k in ("case_sha256", "rendered_sha256", "token_ids_sha256"))):
            raise ValueError("invalid or duplicate receipt case")
        result[row["id"]] = row
    return result


def review(approved, observed):
    a, b = indexed(approved), indexed(observed)
    issues = []
    for case in sorted(a.keys() | b.keys()):
        if case not in a:
            issues.append({"id": case, "difference": "unexpected"})
        elif case not in b:
            issues.append({"id": case, "difference": "missing"})
        else:
            for key in ("case_sha256", "rendered_sha256", "token_ids_sha256", "token_count"):
                if a[case][key] != b[case][key]:
                    issues.append({"id": case, "difference": key})
    return {"matched": not issues, "approved_cases": len(a), "observed_cases": len(b), "issues": issues}


def add_review_arguments(parser):
    parser.add_argument("approved", type=Path)
    parser.add_argument("observed", type=Path)
    parser.add_argument("--require-approved-sha256", required=True)


def run_review(args):
    try:
        approved, sha = read_json(args.approved)
        if sha != args.require_approved_sha256:
            raise ValueError("approved receipt digest mismatch")
        result = review(approved, read_json(args.observed)[0])
    except (OSError, ValueError, TypeError, RecursionError):
        print("Invalid or unpinned chat-token receipt.", file=sys.stderr)
        return 2
    print(json.dumps(result, sort_keys=True))
    return int(not result["matched"])


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="command", required=True)
    o = sub.add_parser("observe")
    o.add_argument("tokenizer_directory", type=Path)
    o.add_argument("cases", type=Path)
    r = sub.add_parser("review")
    r.add_argument("approved", type=Path)
    r.add_argument("observed", type=Path)
    r.add_argument("--require-approved-sha256", required=True)
    args = p.parse_args()
    try:
        if args.command == "observe":
            import os
            os.environ["HF_HUB_OFFLINE"] = "1"
            os.environ["TRANSFORMERS_OFFLINE"] = "1"
            from transformers import AutoTokenizer
            if not args.tokenizer_directory.is_dir():
                raise ValueError("expected trusted local tokenizer directory")
            tokenizer = AutoTokenizer.from_pretrained(str(args.tokenizer_directory.resolve()),
                local_files_only=True, trust_remote_code=False)
            cases, _ = read_json(args.cases)
            result = observe(tokenizer, cases)
            code = 0
        else:
            approved, sha = read_json(args.approved)
            if sha != args.require_approved_sha256:
                raise ValueError("approved receipt digest mismatch")
            result = review(approved, read_json(args.observed)[0])
            code = int(not result["matched"])
    except (OSError, ValueError, TypeError, ImportError, RuntimeError) as exc:
        p.exit(2, f"Unable to review chat tokens: {exc}\n")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
