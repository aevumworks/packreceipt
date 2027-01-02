# Preview an explicit Python download candidate before installation

A version string is not enough to reproduce a Python build. An offline
user may need to know which stable build, implementation and target an
available catalog supports before approving any installation. This is
motivated by [uv #24255](https://github.com/astral-sh/uv/issues/24255).

Actual uv 0.13.15 and 0.14.0 were queried on Linux x86_64 using
`uv --offline --no-config python list REQUEST --only-downloads
--all-platforms --all-arches --output-format json` in a temporary
directory, with a temporary cache. No interpreter was downloaded or
installed; other platforms are catalog entries, not tested installations.

Ten policy cases per version: version prefixes, exact patch,
free-threaded CPython, PyPy, Linux GNU/musl, Windows x64/ARM64,
macOS ARM64, and an alpha-only prefix. In both versions nine
stable matches and one explicit no-stable-match were reproduced
with a separately calculated selection. The unrestricted 3.x catalog
starts with a 3.16 alpha, so choosing the first row is not equivalent
to a stable policy. More importantly, seven of the nine selected
**identical version keys** have different build URLs between the two
catalog revisions (20261211 versus 20261215). No artifact was fetched,
so this is a catalog identity difference, not proof bytes changed.

The selector requires an independently explicit implementation,
variant, OS, architecture, libc and numeric version prefix. It
chooses the highest stable version among matching records and refuses
inconsistent or duplicate catalog keys. This is an explicit policy on
the saved catalog, not a reconstruction of uv's actual installation
selection. It does not resolve aliases, host compatibility, caches or
arbitrary PEP 440 specifications. Save the captured catalog and pin its
SHA-256. The resulting exact key and URL can be compared against an
independently approved prior selection.

```sh
python -S -B -m packreceipt uv-python-candidate catalog.json policy.json --require-catalog-sha256 CATALOG_HASH
# Optional: compare selected key and exact URL against prior approval
python -S -B -m packreceipt uv-python-candidate catalog.json policy.json --require-catalog-sha256 CATALOG_HASH --expect-key APPROVED_KEY --expect-url APPROVED_URL
```

Exit 0 matches explicit policy (and optional selection), 1 means no
stable candidate or expected identity mismatch, 2 means unavailable
or invalid evidence. Both inputs stay unchanged. This tool never
downloads or executes a selected URL; payload identity requires an
independent archive checksum.

## Replay actual catalog drift

The [saved 0.13.15 catalog](uv-python-candidate/catalog-01315.json)
and [saved 0.14.0 catalog](uv-python-candidate/catalog-0140.json) are
the actual native 3.12 listings. Use the included [explicit policy](uv-python-candidate/policy.json).

```sh
python -S -B -m packreceipt uv-python-candidate examples/uv-python-candidate/catalog-01315.json examples/uv-python-candidate/policy.json --require-catalog-sha256 70a722c780ffe18541eff228a1a67f3ce79212f2c2e037edf26f0001d1bb39a2
python -S -B -m packreceipt uv-python-candidate examples/uv-python-candidate/catalog-0140.json examples/uv-python-candidate/policy.json --require-catalog-sha256 d76d109a7d43481891efc9e2ae5d030f734f7cb5f457c12af7dfdca33bdaab5a
```

Both choose `cpython-3.12.16-linux-x86_64-gnu`, but the exact URL embeds a
different build revision. The test runs both CLI calls with the first
URL as prior approval: first exits 0, second exits 1.

## Bind the selected URL to the official release checksum declaration

The official Python-build-standalone release checksum lists for
[20261211](https://github.com/astral-sh/python-build-standalone/releases/download/20261211/SHA256SUMS)
and [20261215](https://github.com/astral-sh/python-build-standalone/releases/download/20261215/SHA256SUMS)
were downloaded (142,210 bytes each; no interpreter archives).
All seven previously observed same-version, changed-URL pairs have
exact matching filename declarations in both lists, and **all seven
declared SHA-256 values differ**. This is independently reproduced in
[the recorded manifest binding](python-build-manifest-observed.json).
It is not a payload readback or cryptographic signature verification.

Use the saved selection receipt from the prior command, its separately
approved SHA-256, an independently pinned official release list and the
release tag:

```sh
python -S -B -m packreceipt python-build-manifest selection.json SHA256SUMS --manifest-tag 20261211 --require-manifest-sha256 MANIFEST_HASH --require-selection-sha256 SELECTION_HASH
```

The release tag must agree with the stable CPython filename and the
known upstream URL shape. The receipt uses the complete manifest with
literal filenames, not a prefix match, and rejects duplicate declarations.
If you have already obtained a trusted ordinary local archive, add
`--archive path/to/archive.tar.gz` to compare its actual streaming
SHA-256 with the declared digest without extracting or executing it.
Exit 0 matches; 1 means missing declaration or wrong payload; 2 invalid
or unavailable. The local archive branch was tested on invented bytes,
not on the seven actual interpreter payloads. The independent pins
must be established outside the receipt; this is not a downloader,
installer, or release signature verifier.

For reproducing the published metadata experiment, the full manifest
SHA-256 values are:

- 20261211: `e05f56ba039170d4c6353b8afa5511f4edda3be7bea13c8650676c52c6854133`
- 20261215: `2184efafbdad3ec0622faf787de467509246f7c03f583a72ba7ffcd8cb461d76`

Download both official lists and run
`python -S -B -m examples.python_build_manifest_replay old.txt new.txt`.
The local 3.12 selected output and manifest result pairs are also stored
under [uv-python-candidate](uv-python-candidate/), with the full file
pins in the actual result.

The 20261211 real declaration receipt was independently reproduced in the
source command, locally built zipapp and offline-installed wheel; all
three emitted identical JSON. The wheel was installed only into a
disposable local directory, without an index or dependencies. No Python
interpreter from any selected build URL was downloaded.
