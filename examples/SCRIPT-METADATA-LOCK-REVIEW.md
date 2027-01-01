# Verify inline Python script requirements survive lock generation

[uv #24213](https://github.com/astral-sh/uv/issues/24213) discusses
PEP 723 metadata on the first line of a UTF-8 BOM source file. We tested
`uv lock --script`, not script execution. The independently approved
source is read as UTF-8 with an optional BOM; its version clauses and
simple exact numeric dependency pins are compared with the generated
lock `requires-python` and direct manifest requirements.

```sh
cd examples
python -S -B script_metadata_lock_review.py approved.py delivered.py.lock --source-sha256 APPROVED_SHA256
```

Requires Python 3.11+ (`tomllib`), no extra package. Exit 0 matches,
1 differs, 2 unavailable. This compares explicit clauses and normalized
simple package names/pins, not general PEP 440 semantic equivalence,
marker evaluation, resolved transitive dependencies, installation or
execution. No source or lock is modified.

Two actual uv releases (0.13.15 and 0.14.0) run on an offline local
metadata-only synthetic wheel, no index and no installation or execution
of the test scripts. Vary source BOM, first/blank/shebang placement,
LF/CRLF, version bounds and an empty or one exact direct pin. All 48 locks per release returned success, but eight lost the approved
Python-version clauses and four of those also lost the direct dependency
pin, exclusively on first-line BOM sources. All 40 other controls per
release matched. Successful lock exit alone is not evidence of retained intent.

```sh
python -S -B -m unittest test_script_metadata_lock_review
python -B script_metadata_lock_native.py /path/to/uv
```

Captures: [0.13.15](script-metadata-01315-observed.json),
[0.14.0](script-metadata-0140-observed.json).
