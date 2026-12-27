# A local pip directory lock does not freeze the source tree

A local project path is deliberately mutable. The pylock directory entry
can identify a project location without recording every source byte.
Our native pip 26.3 experiment builds an invented local project using a
tiny self-contained, offline PEP 517 backend. It creates a real
`pylock.toml`, then installs it into a disposable target directory.
Only the original source payload changes. The same byte-identical lock
then successfully installs different module bytes into a second target.

| Fixture | Lock SHA-256 unchanged | Source receipt | Installed module |
| --- | --- | --- | --- |
| Initial approved source | yes | matches | approved bytes |
| After first install | yes | matches | approved bytes |
| Changed payload, same path | yes | differs | changed bytes |

Both native pip installs complete without an index or external package.
The source backend writes only the fixture wheel to pip's temporary
directory, and the first install leaves the three approved source files
unchanged. The installed module is read as bytes, never imported.
This is an intentionally mutable local package behavior, not a claim
of an installer security bug or a substitute for pinning a wheel archive.

```sh
python -B -m examples.local_lock_source_replay
```

The replay requires Python 3.11+ and a native pip version with `pip lock`
(tested 26.3); [recorded outcomes](local-lock-source-observed.json).

## Independently approve a local source roster before building

For an already approved PEP 751 local-directory-only lock, explicitly
admit a workspace root, the lock file, and its independently retained
SHA-256. Create the separate receipt before the build or source changes:

```sh
python -m packreceipt pip-local-source-contract workspace workspace/locks/pylock.toml --require-lock-sha256 APPROVED_HEX --out approved-sources.json
python -m packreceipt pip-local-source-review workspace workspace/locks/pylock.toml approved-sources.json --require-contract-sha256 CONTRACT_HEX
```

The tool needs the standard-library TOML parser (Python 3.11+); the
other PackReceipt commands still support Python 3.10. It accepts a
conservative unconditional pylock v1 subset: only local directory
packages with relative POSIX paths and optional boolean editable flag.
Relative parent components are allowed only within the explicitly
admitted workspace. Absolute paths, workspace escape, linked directories,
overlapping source trees, mixed archive/VCS entries, conditionals and
duplicate normalized package names are refused. Lock bytes and its
workspace-relative location are pinned, and project locations and file
rosters are recorded independently. Quiet ordinary source trees have
a per-project budget of 4,096 entries and 256 MiB. Every ordinary file
is included (no implicit ignore list); create the receipt outside the
approved source trees. The capture creates a new file exclusively.

Verification hashes the actual quiet source trees again. It reports
changed, added and removed relative file names per package. Exit 0
matches, 1 differs, 2 unavailable or invalid evidence. This is a
pre-build file-payload receipt, not a check of empty directories, modes,
compiler/build environment, package metadata, the built wheel, actual
installation integrity, or post-approval changes. It does not invoke
pip, execute a build backend, install code or modify source files.
If a build writes generated metadata into the source, that is a new
source snapshot, not an automatic excuse to ignore differences.
