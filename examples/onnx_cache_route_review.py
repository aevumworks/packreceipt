"""Check an independently approved recurrent input/output route map."""
import argparse
import hashlib
import json
from pathlib import Path
from collections import Counter

def unique_pairs(pairs):
    result = {}
    for k, v in pairs:
        if k in result:
            raise ValueError("duplicate JSON member")
        result[k] = v
    return result

MAX_JSON = 2 * 1024 * 1024


def read(path):
    with Path(path).open("rb") as f:
        raw = f.read(MAX_JSON + 1)
    if len(raw) > MAX_JSON:
        raise ValueError("route map exceeds review budget")
    return json.loads(raw, object_pairs_hook=unique_pairs), hashlib.sha256(raw).hexdigest()


def parse(doc, approved):
    if (not isinstance(doc, dict) or set(doc) != {"schema", "graph_sha256", "routes"}
            or doc["schema"] != "packreceipt.onnx-cache-route.v1"
            or not isinstance(doc["graph_sha256"], str) or len(doc["graph_sha256"]) != 64
            or any(x not in "0123456789abcdef" for x in doc["graph_sha256"])
            or not isinstance(doc["routes"], list) or not 1 <= len(doc["routes"]) <= 4096):
        raise ValueError("invalid route document")
    result = {}
    for row in doc["routes"]:
        if (not isinstance(row, dict) or set(row) != {"input", "previous_output"}
                or any(not isinstance(row[k], str) or not row[k] or len(row[k]) > 1000 for k in row)
                or row["input"] in result):
            raise ValueError("invalid or duplicate destination input")
        result[row["input"]] = row["previous_output"]
    if approved and len(set(result.values())) != len(result):
        raise ValueError("approved routes must be one-to-one")
    return result


def review(approved, observed):
    a, b = parse(approved, True), parse(observed, False)
    if approved["graph_sha256"] != observed["graph_sha256"]:
        raise ValueError("graph pin mismatch")
    issues = []
    for name in sorted(a.keys() | b.keys()):
        if name not in a:
            issues.append({"input": name, "difference": "unexpected"})
        elif name not in b:
            issues.append({"input": name, "difference": "missing"})
        elif a[name] != b[name]:
            issues.append({"input": name, "difference": "wrong_previous_output",
                           "expected": a[name], "observed": b[name]})
    duplicates = sorted(x for x, n in Counter(b.values()).items() if n > 1)
    return {"matched": not issues and not duplicates, "approved_count": len(a),
            "observed_count": len(b), "duplicate_sources": duplicates, "issues": issues}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("approved", type=Path)
    p.add_argument("observed", type=Path)
    p.add_argument("--require-approved-sha256", required=True)
    p.add_argument("--graph", type=Path, required=True, help="trusted local graph file (no external weights opened)")
    args = p.parse_args()
    try:
        a, sha = read(args.approved)
        parse(a, True)
        if sha != args.require_approved_sha256:
            raise ValueError("approved route digest mismatch")
        with args.graph.open("rb") as f:
            graph = f.read(16 * 1024 * 1024 + 1)
        if len(graph) > 16 * 1024 * 1024 or hashlib.sha256(graph).hexdigest() != a.get("graph_sha256"):
            raise ValueError("graph file does not match approved pin")
        result = review(a, read(args.observed)[0])
    except (OSError, ValueError, TypeError) as exc:
        p.exit(2, f"Unable to review cache routing: {exc}\n")
    print(json.dumps(result))
    return int(not result["matched"])


if __name__ == "__main__":
    raise SystemExit(main())
