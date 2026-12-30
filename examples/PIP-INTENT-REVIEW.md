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
