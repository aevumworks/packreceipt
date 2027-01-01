# Versioned zipapp names can collapse distinct builds

[CPython #165268](https://github.com/python/cpython/issues/165268)
reports suffix replacement when a source directory contains a dot.
On actual CPython 3.12.16 and 3.13.5 we built 12 invented source
directories in sequence, twice per version: default zipapp output and
explicit appended `.pyz` filenames. No archive was executed.

| Each native runtime | Files delivered | Exact name and entrypoint identity |
| --- | ---: | ---: |
| Default target | 7 | 2/12 |
| Explicit appended target | 12 | 12/12 |

Four default names collide. Eight approved names are missing, and two
present approved names contain a different source's entrypoint. All
native create operations complete successfully. Explicit targets are
positive controls on fresh temporary directories, not permission to
overwrite existing files. See the [3.12 capture](zipapp-name-312-observed.json)
and [3.13 capture](zipapp-name-313-observed.json).

## Independently pin the intended artifact names

Make an approved JSON array with source **basenames** and independent
SHA-256 of each original `__main__.py` file:

```json
[{"name":"app.v1","main_sha256":"<64 lowercase hexadecimal digits>"}]
```

```sh
python -S -B -m packreceipt.zipapp_name_receipt approved.json --require-plan-sha256 SHA256
python -S -B -m packreceipt.zipapp_name_receipt approved.json delivered --require-plan-sha256 SHA256
```

The first command predicts the tested 3.12/3.13 default suffix names
and lists colliding names, with explicit full appended targets. The
second checks each exact expected target, not whichever files happen
to exist. An independently pinned entrypoint digest detects a wrong
source under a correct name. Only the declared entrypoint is checked,
not full archive membership, launcher behavior or metadata. Use
PackReceipt's complete archive comparison separately when required.
The tool neither produces nor executes archives, and does not write
or delete files. Use quiet trusted directories with unique ordinary
basenames; conservative NFC/casefold ambiguity check is not a full
portable-filename policy. Limits: 1,000 rows, 1 MiB plan, 64 MiB
ordinary ZIP, 10,000 members, 1 MiB entrypoint. Exit 0 matches/plan,
1 missing or different, 2 unavailable/invalid evidence.

Native replay:
`python -S -B -m examples.zipapp_name_native`.
Source originals and generated examples are invented; the default
behavior is observed only on the two specified runtime versions.
