# A valid wheel can collapse two archive members into one installed path

The [PyPA wheel format](https://packaging.python.org/en/latest/specifications/binary-distribution-format/) separates archive unpacking from destination spreading. The archive root is installed under purelib or platlib; the matching .data subtree can supply files to either destination. Those two libraries often share one directory.

With native pip 26.3 (CPython 3.12, Linux), five fictional wheels have perfect independent RECORD verification and matching tags. All five install into fresh disposable targets with exit 0. Four collapse two archive file inputs to one installed path; the distinct control keeps both. Even identical bytes are not a distinct delivery of two inputs. These are synthetic boundary fixtures, not claims about popular package releases.

```sh
python -S -B -m packreceipt wheel-review received.whl --require-coinstalled-libs
python -B -m examples.wheel_spread_replay
```

The optional read-only policy maps exact case-sensitive regular-file paths under
the archive root and the matching .data/purelib and .data/platlib subtrees
to a common logical library directory. It reports duplicate destinations and
file/descendant conflicts without extracting or installing the wheel. RECORD
must pass independently. Non-library data, scripts and headers are counted but
excluded; unknown scheme or foreign spread prefix is refused. Specify this
policy only for a coinstalled purelib/platlib target. It does not prove full
installation integrity: existing environment files, script entrypoint
generation, case folding, normalization, symlinks, and distinct or nested
scheme directories are outside this exact projection. It does not predict
which input wins at a collision or execute candidate source. On exit 1
inspect the listed sources; 2 indicates unavailable evidence.

[Recorded native outcomes](wheel-spread-observed.json). The replay uses local
generated harmless wheels, no package index, and no candidate imports.

## Cross-distribution ownership is a separate check

A practical motivation is the [OpenCV packaging guidance](https://github.com/opencv/opencv-python/blob/4.x/README.md#installation-and-usage),
which says to install only one flavor because all share the same Python
package namespace. The following experiment is deliberately smaller;
it does not download or install OpenCV.

One wheel may be internally consistent and project every member to a
distinct destination, while a second independently valid wheel claims the
same final file. Native pip 26.3 installed all five pairs of fictional
wheels successfully; four pairs had two installed RECORD ownership
claims but only one distinct library path. Three of those pairs had one
installed RECORD hash/size claim disagreeing with the installed bytes.
The fourth uses identical bytes: both installed digests match, but the
ownership collision remains. The distinct namespace control has two
claims and two files. No candidate source was executed.

```sh
python -S -B -m packreceipt wheel-set-review first.whl second.whl
python -B -m examples.wheel_set_spread_replay
```

Supply the actual selected wheel set, not a directory of candidate
alternatives. This review uses the same coinstalled, case-sensitive,
regular-file projection as the single-wheel opt-in. It independently
checks RECORD and filename/internal tags on the same bounded byte
snapshot of each file, displays SHA-256 and identifies all colliding
owners. A shared directory with distinct files is not a collision.
Identical content at the same destination is still a collision. Results
do not depend on input order. A failed member receipt makes coverage
incomplete, not an all-clear; unavailable or ambiguous inputs return 2.
At most 64 unique basenames, 128 MiB total archive bytes and expanded
bytes, and 10,000 total members. This does not resolve dependencies,
select a wheel compatible with a target, model the existing environment,
or predict installer ownership/uninstall behavior. No installation is
performed by the receipt itself.

[Recorded native outcomes](wheel-set-spread-observed.json).

## Real public wheel calibration: OpenCV on Windows ARM64

The exact public [opencv-python 5.1.0.95](https://pypi.org/project/opencv-python/5.1.0.95/#files)
and [opencv-python-headless 5.1.0.95](https://pypi.org/project/opencv-python-headless/5.1.0.95/#files)
Windows ARM64 wheels were downloaded and verified against their
PyPI-published SHA-256 digests. Each has 47 regular archive members and
individually passes the RECORD, tag, and destination checks. Together
they have 94 input files for 53 exact projected paths: 41 destinations
are shared. An independent streamed comparison of actual member bytes
found 38 identical and three differing shared files, including
`cv2/cv2.pyd`. This validates the practical warning in the upstream
documentation. The packages were not installed or imported.

One large binary in each wheel exceeds the original 32 MiB member
limit, so the default command correctly refuses evidence with exit 2.
The new explicit `--max-member-mib 64` option allows the experiment
without removing the combined 128 MiB archive and expanded-byte budgets.
The larger policy is visible in the JSON receipt; the default remains
32 MiB. Only the selected-wheel review exposes this option.

Place only these two specific wheels in a local directory and run:

```sh
python -B -m examples.public_opencv_wheel_set_replay downloaded-wheels
```

The trial checks the pinned filenames, lengths and SHA-256 before
review; it runs both individual and combined CLI checks, both input
orders, and verifies actual member digests independently. It never
downloads, installs, imports or executes the wheel contents.
[Exact observed counts and pins](public-opencv-wheel-set-observed.json).

## Combine exact pip planning, artifact delivery and shared-path checks

If a selected wheel set already has an independently approved identity
roster and a real pip dry-run report, use one read-only gate:

```sh
python -S -B -m packreceipt pip-plan-review approved.json pip-report.json --require-contract-sha256 HEX --wheelhouse downloaded --require-coinstalled-libs --max-member-mib 64
```

The existing approved plan and exact flat wheelhouse checks must both
pass before library projection runs. The hash of the actual in-memory
archive snapshot is compared again to its approved SHA-256; an earlier
folder hash is not authorization to inspect altered bytes. If identity
does not match, the optional projection is marked unqualified instead of
making a false all-clear. The combined gate retains the coinstalled,
exact case-sensitive regular-file limits and requires a pinned contract.
Use a complete dependency plan for the intended install: this check
does not infer omitted dependencies or inspect an installed environment.

The [fictional replay](pip-plan-library-observed.json) uses actual dry-run
reports: a disjoint set passes, a collided set has matching approved
plan and delivered bytes but fails projection, same-version substitutions
and plan omission fail admission. A controlled byte substitution between
folder review and projection is independently refused.

```sh
python -B -m examples.pip_plan_library_replay
python -B -m examples.public_opencv_pip_plan_replay downloaded-wheels
```

The second trial uses the same pinned real ARM64 artifacts above,
with native pip dry-run targeted at CPython 3.12 Windows ARM64 abi3.
Both a single-wheel plan and a two-wheel plan successfully resolve
the explicitly supplied files (no dependency resolution was requested).
Both exact wheelhouses pass, but the pair fails the 41-path library
check; the single choice passes. [Recorded outcomes](public-opencv-pip-plan-observed.json).
The CLI and trials do not install or import candidate packages.
