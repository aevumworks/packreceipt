# A version can be valid but incompatible with a chosen package resolver

The [uv report #24230](https://github.com/astral-sh/uv/issues/24230)
describes an unusually long development-release suffix that pip accepts
and uv refuses. Rather than downloading the referenced package, we
created fictional metadata-only wheels with independent exact version
and SHA-256 values. The experiment uses pip dry-run and uv offline compile
with the local wheelhouse, binary-only resolution and no remote index.
It does not install the fictional distributions or run package code.

Four suffix types (`.dev`, `.post`, `a`, `rc`) and six integers
(including zero and just below/at/above the reported maximum) produce
24 exact version requests per uv release. Python packaging 26.4 accepts
each canonical fixture spelling. The pip 26.3 dry-run report identifies
the expected wheel version **and exact archive hash** for every request.

| Actual uv | Requests | uv exact version/hash plan | Rejected by observed suffix limit |
| --- | ---: | ---: | ---: |
| 0.13.15 | 24 | 12 | 12 |
| 0.14.0 | 24 | 12 | 12 |

In both uv versions, each tested suffix type succeeds at
18446744073709551614 and fails at 18446744073709551615 and above.
Across the 48 pairs, pip identifies all 48 expected wheels; uv returns
24 exact version/hash plans, and rejects 24 with the numeric parse limit.
This is compatibility evidence, not a claim that those PEP 440 versions
are intrinsically invalid, that every tool has the same limit, or that
a particular package's code works after installing.

The small standard-library preflight returns an explicit flag for the
observed limit rather than rewriting a version or choosing an older
distribution. It compares bounded decimal strings without narrowing to
a fixed-width integer. It supports a restricted canonical release
prefix (2–4 short integer components) and one numeric dev/post/a/b/rc
suffix. Actual native measurements cover the fixed prefix 0.1 and four
suffix classes; the additional b spelling has a unit control, not a
native replay claim.

```python
from packreceipt.uv_version_profile import assess_suffix
print(assess_suffix("0.1.dev2026122715251800000402"))
```

```sh
python -m pip install pip==26.3 packaging==26.4 uv==0.14.0
python -B -m examples.uv_version_suffix_replay
python -S -B -m unittest tests.test_uv_version_profile
```

Repeat in a separate isolated environment with uv==0.13.15. Captured
actual results: [0.13.15](uv-version-suffix-01315.json),
[0.14.0](uv-version-suffix-0140.json).
The profile reports an incompatibility of the observed uv versions,
not approval to bypass the intended dependency pin, modify an
existing environment, or download from an untrusted source.

## First-class read-only command

Use the bundled fixture to try it in the source checkout (no uv,
packaging, or pip needed for review):

```sh
python -S -B -m packreceipt uv-version-suffix-review examples/uv-version-suffix-approved.json --require-contract-sha256 0a0cb2aa5311779eb1f6f5746182394fd7b87705d6e0b52bd9a981c4aa61d705
```

The two selected distributions use the observed exact boundary and its
next integer. The first is within the observed limit; the second is
outside it, so the command exits 1. Exit 0 means the selected roster is
within that limit. Exit 2 means an unsupported or unapproved input
(including stable versions without a selected numeric suffix, because
this is deliberately a suffix-only profile). It is not a full resolver
or PEP 440 validator.

For your own review, create an independently approved JSON mapping of
canonical distribution names to exact selected canonical versions using
the schema in `uv-version-suffix-approved.json`. Preserve its SHA-256.
The command never resolves, installs, changes, or chooses a package.
It accepts at most 4096 selected versions under the existing JSON byte
budget and reports each observed compatibility decision.

The [packaged CLI replay](uv_version_suffix_cli_replay.py) applies all
24 recorded native decisions individually, the combined named roster,
and four unsupported/stale controls. Each is executed through the
source checkout, built portable zipapp, and independently installed
development wheel. Both uv version datasets yield 87 invocations each:
36 exit 0, 39 exit 1, 12 exit 2. All entrypoints have identical verdict
objects and preserve the approval file bytes. These are local development
builds, not a new release.
