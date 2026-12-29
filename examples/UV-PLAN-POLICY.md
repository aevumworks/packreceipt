# A satisfiable uv plan can violate your approved stable-version roster

[uv #24235](https://github.com/astral-sh/uv/issues/24235) describes an
unexpected old/pre-release dependency selection on a real index. We
constructed a separate **fictional local wheelhouse** with an analogous
constraint topology: `fixturearray` 2.6.0/2.5.5; recent `fixturejit`
0.68.x versions need array <2.6, old 0.53.1 and pre-release 0.63.0b1 do
not; `fixturesparse` requires `fixturejit`.

Actual uv 0.13.15 and 0.14.0 ran `pip compile` twice per case, reversing
the top-level requirements. The synthetic fixture does not reproduce the
reported order dependence: both permutations agree in each case, and both
versions agree. All 16 plans exit zero and their generated SHA-256 values
match actual local wheel bytes. The wheel-only, offline compile requests
Python 3.14; the host may have another version, but no sdist builds,
interpreter downloads, or candidate code execution are performed.

| Declared resolution policy | Array | JIT | Approved stable roster |
|---|---|---|---|
| Unconstrained | 2.6.0 | 0.53.1 | No |
| JIT >= 0.61 constraint | 2.6.0 | 0.63.0b1 | No |
| Same floor, prerelease disallow | 2.5.5 | 0.68.1 | Yes |
| Exact approved versions | 2.5.5 | 0.68.1 | Yes |

A satisfying solution is not necessarily the independently approved
one. This is a synthetic policy test, not a universal resolver bug or
claim about the actual NumPy/Numba release metadata.

The read-only `packreceipt.uv_lock_review` accepts a restricted exact
compile output (one `name==version` plus one SHA-256 continuation line
per distribution, no comments/markers/index directives/extras/multiple
platform hashes). The JSON approved roster maps canonical names to
`version` and `sha256` fields independently retained before resolution.
It checks each selected wheel's literal version/hash and full distribution
membership; missing/extra/changed entries differ. It is not a dependency
solver, lockfile installer or proof of successful installation.

```sh
python -S -B -m packreceipt.uv_lock_review approved.json requirements.txt --require-contract-sha256 APPROVED_SHA256
python -S -B -m unittest tests.test_uv_lock_review
python -B -m examples.uv_plan_policy_replay --uv uv
```

Exit 0 exact, 1 differs, 2 invalid/unavailable. The native replay also
independently hashes each local wheel. See the two pinned observations
`uv-plan-01315-observed.json` and `uv-plan-0140-observed.json`.

## First-class packaged command

```sh
python -S -B -m packreceipt uv-lock-review approved.json requirements.txt --require-contract-sha256 APPROVED_SHA256
```

The same command is available in a built portable zipapp and installed
wheel. `python -B -m examples.uv_lock_cli_replay --uv uv` builds both
locally and compares the exact receipts from each entrypoint for eight
actual uv compile captures plus stale approval, duplicate lock rows,
and a changed SHA-256 without changed version. Each uv version produces
33 identical exit decisions/receipts across the three entrypoints
(12 pass, 15 differ, 6 invalid); no candidate dependency is installed or
executed. Only the project's own locally built wheel is installed into
a disposable directory. No release has been published by this trial.

For separately checking whether a canonical version suffix falls outside
the observed uv parser limit, see [version suffix compatibility](UV-VERSION-SUFFIX.md).
