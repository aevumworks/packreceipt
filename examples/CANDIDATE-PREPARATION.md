# Prepare a verified local candidate, not a release

A candidate should be independently built and installed, not just named
"release". PackReceipt's development checkout now provides a local preparation
command that combines the separate reproducibility and artifact gates.

```sh
python -B scripts/prepare_candidate.py --out-dir candidate --source-date-epoch 1700000001
```

Use a trusted quiet source checkout, local pip/setuptools/wheel and Python
with venv support. The output directory must be new. The tool:

1. Snapshots only the checked-in release roster and records a canonical
   SHA-256 over paths, lengths and file digests. For a separately approved
   source snapshot, pass its digest as `--expected-source-sha256`.
2. Creates two independent source staging directories with different mtimes,
   prepares portable ZIP, source bundle, wheel and checksum list using the
   explicitly chosen epoch, and requires all four artifact byte digests
   and both eight-gate release-set receipts to agree.
3. Installs a generated wheel in a new local virtual environment using
   `--no-index --no-deps`, runs the actual installed smoke tests outside
   the source checkout, and compares console and isolated portable demo
   output byte-for-byte. No real user data is used.
4. Rechecks the declared source digest and writes one
   `candidate-receipt.json` only after all steps succeed.

The report includes the actual local toolchain, source digest, artifact
digests, validated check names and smoke/demo evidence digests. It explicitly
records `published:false`. No network package-index requests, tags, version
bump, upload or publication are performed. The output retains attempts,
logs, staged sources and artifacts for inspection. On failure no passing
receipt is emitted; choose a new out-dir for another attempt. Source paths
must not change during this local test.

This proves same-toolchain reproducibility and declared artifact acceptance,
not source authenticity, reproducibility on every OS or permission to publish.
An unreleased development version remains unreleased. A future release
requires an independent release decision and version review.

The real candidate CI exercises this complete local command on Linux; existing
CI separately covers Windows and other native delivery controls. The verified
candidate artifacts are not uploaded by that workflow.
