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

The first two native pip installs complete without an index or external package.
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

## Try it without pip or installing anything

From a source checkout, Python 3.11+ only:

```sh
python -S -B -m examples.try_local_lock
```

This fictional, temporary two-file source tree needs no pip or network.
It invokes the actual CLI: an unchanged relocated copy returns 0,
a copy with changed/removed/added files returns 1, and an incorrect
independent contract pin returns 2. The original source and lock
remain unchanged. No build or package install is attempted.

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

## Relocate the approved workspace without accepting source drift

The independently pinned approval records the lock's workspace-relative
path and each source directory's relative path and exact file roster.
Copying the entire admitted tree to a new workspace root should preserve
the receipt; replacing a same-named project's bytes at that location
should not.

The replay also copies the lock and approved three-file project into a
separate temporary workspace. The relocated copy matches and a third
actual offline pip installation yields the approved module. Changing
only the relocated source payload rejects the receipt, while a fourth
actual installation produces the altered bytes under the same
byte-identical lock. The original approval remains unchanged. This is
a relocation control, not assurance of build reproducibility from all
possible environments.

Our package qualification additionally invokes the actual source,
local zipapp and freshly installed wheel CLIs against an approved
workspace with a lock under a `locks/` directory referencing
`../pkg`. All three command paths compile byte-identical contracts,
accept an unchanged relocated tree, reject its modified payload and
refuse the wrong contract pin (12 commands). The packaged trial does
not publish or install third-party code; it builds and installs the
local PackReceipt wheel into a disposable directory.

## Rebase a local-only lock after creating it at a common workspace root

[pip #14529](https://github.com/pypa/pip/issues/14529) describes parent or
sibling local paths that the native `pip lock` creator refuses.
Actual pip 26.3.1 in our fictional tree rejected locking a sibling
from the app folder (exit 2). Locking the same project from the common
workspace root succeeded (exit 0). A separately created local candidate
under app/locks preserved the source directory roster, passed the
source-payload receipt, and installed the expected module bytes
into a disposable target using offline pip. The original lock stayed
byte-identical. This does not require changing pip or installing any
outside project.

```sh
python -m packreceipt pip-local-lock-rebase workspace workspace/pylock.toml workspace/app/locks/pylock.toml --require-lock-sha256 APPROVED_HEX
```

This command requires Python 3.11+ for the standard-library TOML parser.
The candidate must be a newly named pylock.toml inside the approved
workspace and outside all declared source trees. Only the existing
unconditional local-directory subset is accepted. Both the original
and candidate location rosters are resolved inside the same explicit
workspace with link checks. The candidate uses deterministic relative
POSIX directory paths, preserves normalized package names and effective
editable flags, and records its new generating tool as PackReceipt.
It is not a byte-for-byte relocation of arbitrary TOML with comments,
mixed sources or conditionals. An existing target is refused. No build
or installation is executed by this command; the result does not
authorize one or verify source payload bytes. Establish an independent
source receipt for the candidate before building.

Native replay: `python -B -m examples.local_lock_rebase_replay` in an
isolated environment with pip 26.3.1.
