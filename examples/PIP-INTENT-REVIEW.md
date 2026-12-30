# Same resolved wheel roster, different requested features

An exact resolver plan of name, version and wheel SHA-256 records which
archives are selected, but not necessarily which roots and extras were
explicitly requested. That distinction matters for reproducing an approved
application installation, even when another direct requirement happens to
pull in the same dependency.

Use an independent approved JSON roster:

```json
{
  "example": {
    "version": "1.0",
    "sha256": "REPLACE_WITH_APPROVED_64_HEX_DIGEST",
    "requested": true,
    "extras": ["plot"]
  }
}
```

For each planned distribution, explicitly specify the expected root flag
and canonical extra list (empty for non-roots), as well as wheel identity.

```sh
python -S -B -m packreceipt pip-intent-review approved.json pip-report.json --require-contract-sha256 APPROVED_SHA256
```

The receipt uses the admitted pip v1 report's `requested`,
`requested_extras` and `metadata.provides_extra`. It distinguishes changed
wheel identity, requested status, requested extras, and extras absent from
the report's declared provisions. It treats an omitted requested-extra
field as empty; malformed types or ambiguous normalization are unavailable.
It never runs pip, fetches or installs archives, or prints archive URLs.
Exit 0 means matches, 1 differs, 2 unavailable.

## Actual offline trial

Five native pip 26.3 dry-run plans from a closed fictional wheelhouse
all succeed and all select the exact same two wheel identities:

| Request | Intent receipt |
| --- | --- |
| app[plot] and dep explicitly | match |
| app without plot and dep explicitly | mismatch: omitted extra |
| app[plot], dep only transitive | mismatch: root flag |
| app[unknown] and dep explicitly | mismatch: unknown extra (pip warns) |
| dep then app[PLOT] | match: equivalent normalized extra |

```sh
python -B -m examples.pip_intent_replay
```

[Native observations](pip-intent-observed.json) are replayed in CI. No
network index, actual install, or package import is needed for the trial.
The checker does not establish pip report authenticity, installed state,
transitive feature activation, dependency-graph validity, or how a future
resolver might choose archives. Use the separate wheelhouse/target receipts
for actual delivered wheel identities. The reported extras are root
intent, not a complete dependency graph. This is development source, not
an update to the existing published release.


## Preserve the distinction while compiling a hash lock

A flat hash requirements file promotes every transitive distribution to a
direct request. Compile independent roots and hash constraints instead:

```sh
python -S -B -m packreceipt pip-intent-lock approved.json --require-contract-sha256 APPROVED_SHA256 --out-dir approved-lock
```

The command creates a new directory, writes exact root requirements
(including selected extras) to `roots.txt` and remaining planned wheel
hash constraints to `constraints.txt`. An existing output directory is
refused. The result includes SHA-256 for both files, and no pip command runs.

Use an independently approved closed wheelhouse and explicit dry-run:

```sh
python -m pip install --dry-run --ignore-installed --no-index --only-binary=:all: --find-links approved-wheels --require-hashes -r approved-lock/roots.txt -c approved-lock/constraints.txt --report candidate-report.json
python -S -B -m packreceipt pip-intent-review approved.json candidate-report.json --require-contract-sha256 APPROVED_SHA256
```

The [native replay](pip-intent-lock-observed.json) uses pip 26.3 and three
synthetic transitive requirement spellings (unbounded, minimum version,
exact version). Across nine plans, all three compiled root/constraint
pairs preserve the wheel identities and root/extra intent. Three flattened
hash locks resolve exactly the same wheels but mark the dependency as an
explicit root; three root-only hashes fail. No installation or external
index is used. This is calibrated on the stated pip version and cases,
not a guarantee for all resolvers, extras, platforms, or constraint
semantics. Always recheck the actual report before accepting a plan.

```sh
python -B -m examples.pip_intent_lock_replay
```
