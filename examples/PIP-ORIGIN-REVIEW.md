# Same package name and version, different declared origin

A local wheel installed by path, the same wheel selected by name from a
local wheelhouse, a regular local project, an editable project, and a
local Git commit can all provide identical distribution names and versions.
The [Python packaging direct-origin specification](https://packaging.python.org/en/latest/specifications/direct-url/)
defines optional installed `direct_url.json` metadata for direct-reference
installs; absence does not establish that a package came from PyPI.

For an independently approved local install declaration, use a JSON plan
such as this (replace the URI and exact digest with approved values):

```json
{"name":"receipt-origin-demo","version":"1.0.0","kind":"local-editable","url":"file:///approved/project"}
```

```sh
python -S -B -m packreceipt pip-origin-review plan.json /selected/example-1.0.dist-info --require-contract-sha256 PLAN_SHA256
```

The five supported plan kinds are `local-archive` (requires `url` and
`sha256`), `local-directory` and `local-editable` (require `url`),
`local-git` (requires `url` and `commit_id`), and `unrecorded` (neither
field). All require the exact canonical name and version. Only local
file URIs and the explicit ordinary metadata forms are supported.
The Git requested revision annotation is not the resolved commit and
is outside the comparison. Exit 0 means the declaration matches the
approved plan, 1 means difference, 2 means unavailable or unsupported.
The receipt shows changed field names and digests; it does not print
origin URIs, follow them, import packages, or modify the environment.

This is **declared metadata only**, not proof of package bytes, a security
scan, or authentication of source claims. In particular, a local editable
project can change after installation, and a missing declaration is only
unrecorded origin. Verify actual source files and installed wheel payloads
separately when they matter.

## Native synthetic install replay

Actual pip 26.3, setuptools 84.2.1 and wheel 0.48.0 installed our fictional
one-module distribution in five fresh local targets, all from local source
or a local wheel. All five reported name `receipt-origin-demo` and version
`1.0.0`. Each declared origin was compared against all five independent
plans: five matched and twenty mismatched. The recorded archive SHA-256
agreed with the actual synthetic wheel and the Git commit matched the
local source checkout. Inputs are never uploaded or fetched by the review.
The test uses no package index, no model API and no remote Git repository.

```sh
python -B -m examples.pip_origin_replay
python -S -B -m unittest discover -s tests -p test_pip_origin_review.py
```

The replay needs pip, setuptools, wheel and Git to produce the local
fixtures. The reviewer has no third-party runtime dependencies. The
[checked-in observation](pip-origin-observed.json) records selected origin
kinds and comparison verdicts, not paths, ephemeral wheel digests or Git
timestamps.

The same three selected fixture declarations were also reviewed through
source CLI, a newly built portable zipapp and a newly built installed
wheel (nine invocations). Output bytes and exit codes matched. These
were local development builds, not published release artifacts.
