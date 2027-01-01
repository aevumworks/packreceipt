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

## Produce a new versioned archive after checking the full source

For a trusted quiet source directory with an existing `__main__.py`,
use the existing full PackReceipt source manifest and its approved
SHA-256. This opt-in builder stages exactly those source bytes and
creates a new destination with the complete source basename:

```sh
python -S -B -m packreceipt scan ./app.v1 --out ./approved.json
# Retain the approved manifest SHA-256 independently before building.
python -S -B -m packreceipt.zipapp_stage ./app.v1 ./delivered ./approved.json --require-manifest-sha256 SHA256
```

The output directory must already exist, must be outside the source,
and both directories must be ordinary/unlinked. The builder compares
the exact source file roster to the approved manifest, reads approved
payloads into a private same-filesystem stage, runs native zipapp
with an explicit output path, then verifies exact archive file path,
size and hash for every approved member before checking the source
again. It does not execute the archive or include unapproved files.
A hard link publishes the staged ZIP as `app.v1.pyz` without replacing
an existing file. On a filesystem without that operation, it refuses.
Existing files and a competing writer's output remain unchanged.
No empty-directory, executable-mode, interpreter, or metadata parity
is claimed; the manifest is file bytes. This is a quiet local directory
contract, not an atomic snapshot under arbitrary concurrent mutation.

Bounds: 1,000 approved files, 32 MiB approved source bytes, existing
`__main__.py`, manifest path portability review, 64 MiB archive size.
Exit 0 published a new verified archive, 2 unavailable/not published.
The tool creates only its own temporary stage and a new output file.

Native stage tests actually build all 12 versioned names on both pinned
Python runtimes with a second nested payload; all 24 new archive
deliveries pass full file and entrypoint identity. Other tests refuse a
changed payload, an unexpected source file, invalid manifest pin,
existing destination, a destination nested inside the source, and a
deterministically simulated competing destination writer.
