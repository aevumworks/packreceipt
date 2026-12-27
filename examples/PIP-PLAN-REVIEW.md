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

## Qualify the actual downloaded wheelhouse, too

Even an admitted correct resolver report is only an observation of the
plan. Compare a separate, settled, flat directory of downloaded wheel files
before installation:

```sh
python -S -B -m packreceipt pip-plan-review approved.json pip-report.json --wheelhouse downloaded-wheels
```

The opt-in result separates `plan_matched` and `wheelhouse.matched`;
the combined verdict requires both. It checks normalized distribution
names, literal versions from filenames, exact SHA-256 of local bytes,
missing/extra files and repeated distributions. It refuses links,
subdirectories, special/unsupported files and over-budget inventory
(4,096 direct files, 2 GiB total). The existing quiet-folder scanner
detects ordinary mutation during hashing; this is not an atomic snapshot
or hostile filesystem guarantee. A wheel with an unchanged hash but
renamed version or platform tag is rejected; the admitted plan's URL basename is compared separately, not treated as independent authentication. No local path is echoed, no
archive is installed, no downloads occur during verification.

The [native six-case example](pip-wheelhouse-observed.json) actually
runs pip dry-run and pip download against a closed local wheelhouse.
After the same correct plan and download, five synthetic changes are
rejected: same-version byte substitution, missing dependency, duplicate
distribution, renamed version and renamed platform tag. Only the untouched wheelhouse passes.
The example is safe to run locally using trusted fictional packages:

```sh
python -B -m examples.pip_wheelhouse_replay
```

For real deployment, retain the independently approved plan contract,
then freeze only an accepted local wheelhouse and use the existing
folder manifest for transport verification. The checker cannot establish
what a later install actually loads.

## Enforce the independently approved identities using conventional pip hashes

The same independently pinned JSON contract can be compiled to a new
plain requirements file, rather than requiring manual duplication:

```sh
python -S -B -m packreceipt pip-lock approved.json --require-contract-sha256 HEX --out requirements.txt
```

This creates one sorted literal `name==version --hash=sha256:...` line
per approved distribution. It refuses an existing output, invalid source
pin, unsupported version form or inventory. It does not run pip;
the requirements file is for the **complete approved roster for one
intended environment** (not a general multi-platform dependency lock,
resolver, or project metadata compiler).

For the approved local wheelhouse, the corresponding ordinary pip dry-run
hash-enforcement invocation is:

```sh
python -m pip install --dry-run --ignore-installed --require-hashes --no-index --only-binary=:all: --find-links downloaded-wheels -r requirements.txt --report resolved.json
```

The actual five-case [native replay](pip-lock-observed.json) confirms pip
accepts the approved pair and rejects same-version substituted bytes,
missing files and a different version. Pip also succeeds with an
**unselected extra wheel**, which the separate wheelhouse inventory
gate rejects. Hash enforcement, exact plan and whole delivered directory
are different questions. The demonstration uses a closed local
wheelhouse of invented packages and does not install code or make API calls.

```sh
python -B -m examples.pip_lock_replay
```
