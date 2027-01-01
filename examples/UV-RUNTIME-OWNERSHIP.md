# Runtime module ownership versus a Python lockfile

[uv issue #21397](https://github.com/astral-sh/uv/issues/21397) asks
for visibility into installed packages outside the lockfile. The tested
uv 0.13.15 already provides those unmanaged module owners in workspace
metadata. This is not a new claim of a uv defect.

Our independent acceptance tool checks an approved import-roster contract
against saved preview-schema workspace metadata. It rejects unmanaged
installed distributions even when their names and versions appear
familiar; resolution membership uses the actual package IDs. It also
detects missing, wrong or ambiguous/unavailable requested owner records.
No package code is imported by the tool. The output omits source paths.
This is metadata evidence, not actual Python import resolution,
namespace behavior, package bytes, or a complete dependency audit.

```sh
python -S -B -m packreceipt uv-runtime-review approved.json uv-metadata.json --require-contract-sha256 APPROVED_SHA256
```

The independently approved JSON has shape
`{"schema":"uv-runtime-roster-v1","modules":{"fixture_alpha":[{"name":"dot-fixture-alpha","version":"1.0"}]}}`.
Pass its exact SHA-256 from the approved source, not the candidate.
Exit 0 matches, 1 differences, 2 unavailable or invalid. The preview
schema may change; a different schema is explicitly unsupported.
The tool reads only the two supplied JSON files (2 MiB each).

## Native offline evidence

```sh
python -B -m examples.uv_runtime_ownership_replay
python -S -B -m unittest discover -s tests -p test_uv_runtime_review.py
```

The replay uses two locally generated, invented wheels in a disposable
directory. It performs no external package download and never changes
the caller's environment or project. Actual uv operations:

| State | uv pip check exit | beta module present | Independent contract |
| --- | ---: | --- | --- |
| both approved | 0 | yes | match |
| beta removed from declarations, inexact sync | 0 | yes | mismatch |
| same retained environment, no-sync metadata | 0 | yes | mismatch |
| explicit exact sync in disposable fixture | 0 | no | match |

All four checks report compatible installed requirements. Only checking
compatibility is insufficient to enforce an approved runtime roster.
The [native capture](uv-runtime-ownership-observed.json) was repeated
byte-identically on uv 0.13.15 Linux. Do not apply exact sync casually
to an existing environment: it can remove packages. This checker never
runs uv or changes installed dependencies.
