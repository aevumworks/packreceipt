# Check the exact wheel identities selected by pip

A dependency version lock does not identify its wheel bytes. Four actual
offline pip dry-run plans in a closed synthetic wheelhouse all exit 0:
the approved pair, same name/version with substituted dependency bytes,
a newer permitted dependency version, and an app that drops its dependency.
Only the first matches the independently approved exact wheel roster.

```sh
python -B -m examples.pip_plan_replay
```

[Expected native report](pip-plan-observed.json). No package is installed
or imported by the demonstration. For your own trusted report, independently
approve canonical distribution names, literal versions and archive SHA-256:

```json
{
  "example": {"version": "1.0", "sha256": "REPLACE_WITH_APPROVED_64_HEX_DIGEST"}
}
```

```sh
python -S -B -m packreceipt pip-plan-review approved.json pip-report.json
```

Use `--require-contract-sha256 HEX` to pin the contract itself. The local
gate compares all `install` entries of pip report version 1, not the
current environment. It admits ordinary file/HTTPS wheel-archive entries
with explicit SHA-256, normalizes distribution name punctuation and case,
preserves literal versions, rejects duplicate normalized names and
conflicting legacy hashes. Missing, extra, version-changed and hash-changed
names are distinguished; input URLs and local paths are not output.

Obtain the intended roster independently of the candidate run; do not
generate approval from the report being evaluated. The example uses
`pip install --dry-run --ignore-installed --only-binary=:all: --no-index`
with a local wheelhouse to include all intended planned entries. This is
a receipt of admitted resolver evidence, not proof of installed contents,
report provenance, signatures, dependency correctness or future resolution.
Exit 0 matches, 1 differs, 2 unavailable. The checker does not run pip or
fetch/install/execute anything.
