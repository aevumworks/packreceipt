"""Review observed first-input dtype of an explicitly selected ORT CPU kernel."""
import argparse
import json
from pathlib import Path

MAX_BYTES = 16 * 1024 * 1024
MAX_EVENTS = 100_000


def unique_pairs(pairs):
    result = {}
    for name, value in pairs:
        if name in result:
            raise ValueError("duplicate JSON member")
        result[name] = value
    return result


def review(events, *, operator, dtype, count, provider="CPUExecutionProvider"):
    if not isinstance(events, list) or len(events) > MAX_EVENTS:
        raise ValueError("expected bounded ORT profile event array")
    if not operator or not dtype or type(count) is not int or not 1 <= count <= MAX_EVENTS:
        raise ValueError("explicit nonempty operator, dtype and positive count required")
    observed = []
    for event in events:
        if not isinstance(event, dict):
            raise ValueError("invalid profile event")
        if event.get("cat") != "Node":
            continue
        name = event.get("name")
        args = event.get("args")
        if not isinstance(name, str) or not isinstance(args, dict):
            raise ValueError("invalid node event")
        if not name.endswith("_kernel_time"):
            continue
        op = args.get("op_name")
        if not isinstance(op, str) or not op:
            raise ValueError("kernel event lacks operator identity")
        if op != operator:
            continue
        inputs = args.get("input_type_shape")
        actual_provider = args.get("provider")
        if (not isinstance(inputs, list) or not inputs or not isinstance(inputs[0], dict)
                or len(inputs[0]) != 1 or not isinstance(actual_provider, str)):
            raise ValueError("selected event lacks unambiguous first-input dtype or provider")
        actual_dtype, shape = next(iter(inputs[0].items()))
        if not actual_dtype or not isinstance(shape, list) or any(type(x) is not int or x < 0 for x in shape):
            raise ValueError("invalid selected kernel type/shape")
        observed.append({"dtype": actual_dtype, "provider": actual_provider})
    return {"operator": operator, "required_dtype": dtype, "required_count": count,
            "required_provider": provider, "observed": observed,
            "matched": len(observed) == count and all(
                x == {"dtype": dtype, "provider": provider} for x in observed)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profile", type=Path)
    parser.add_argument("--operator", required=True)
    parser.add_argument("--dtype", required=True)
    parser.add_argument("--count", required=True, type=int)
    parser.add_argument("--provider", default="CPUExecutionProvider")
    args = parser.parse_args()
    try:
        if args.profile.stat().st_size > MAX_BYTES:
            raise ValueError("profile exceeds review budget")
        with args.profile.open("rb") as source:
            raw = source.read(MAX_BYTES + 1)
        if len(raw) > MAX_BYTES:
            raise ValueError("profile exceeds review budget")
        result = review(json.loads(raw, object_pairs_hook=unique_pairs),
                        operator=args.operator, dtype=args.dtype, count=args.count,
                        provider=args.provider)
    except (OSError, ValueError, TypeError) as exc:
        parser.exit(2, f"Unable to review profile: {exc}\n")
    print(json.dumps(result))
    return int(not result["matched"])


if __name__ == "__main__":
    raise SystemExit(main())
