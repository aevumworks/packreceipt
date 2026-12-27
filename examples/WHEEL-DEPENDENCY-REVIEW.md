# Check a wheel's dependency declarations before installing

A wheel can have a complete, consistent RECORD and matching platform
tags while a required dependency has disappeared. In seven actual
offline pip dry-run resolution cases, all old wheel-review checks and
all resolver invocations succeed, but five differ from the approved
literal dependency declarations. Dropping the requirement or adding
a false marker omits the dependency; changing the pin selects 2.0
instead of 1.0. The remaining changes alter the declared extra or
supported Python range even when the current resolver plan is identical.

Author the explicit selected declarations independently:

```json
{
  "requires_python": ">=3.10",
  "requires_dist": ["packreceipt_demo_dep==1.0"],
  "provides_extra": ["demo"]
}
```

```sh
python -S -B -m packreceipt wheel-review received.whl --dependency-contract approved.json
```

Supply `--require-dependency-contract-sha256 HEX` to bind the approved
contract bytes. This opt-in gate compares exact literal header values,
ignoring header order and outer horizontal whitespace but preserving
internal spelling and duplicate occurrences. Null means no Requires-Python.
Empty arrays mean no declarations. A differently formatted but equivalent
requirement may differ; this is not a PEP 508 semantic solver or a
transitive dependency lock. It verifies one same-archive METADATA after
the RECORD check, with bounded explicit non-folded ASCII selected headers.

The receipt exits 0 for all requested checks matching, 1 for mismatch,
and 2 for unavailable evidence. It reads but never installs, executes or
downloads the wheel/dependencies. The separate native replay uses only
benign synthetic wheels and a closed local wheelhouse:
```sh
python -B -m examples.wheel_dependency_replay
```
[Expected results](wheel-dependency-observed.json).
