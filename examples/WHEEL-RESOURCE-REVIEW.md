# A valid wheel can still omit a required package resource

The [Python wheel format](https://packaging.python.org/en/latest/specifications/binary-distribution-format/)
records hashes of the files that were packaged. This cannot tell an
installer which additional files should have been packaged in the first
place. A package that installs successfully may still fail at its
normal runtime entry point because the build omitted resource data.

## Actual build and install replay

```sh
python examples/wheel_resource_replay.py
```

This builds two tiny fictional packages locally using already-installed
pip, setuptools and wheel, without index access, dependency resolution
or build isolation. The package's documented function reads its
fictional schema.json using Python's importlib.resources. The negative
control deliberately excludes package data; the other build explicitly
includes the data. Each wheel is installed into its own temporary target
and tested from outside the source tree. The replay verifies the CRC
and all RECORD paths and SHA-256 values of the two generated archives.
No real package is modified, installed from a public index, or uploaded.

Observed on CPython 3.12.16, pip 26.3, setuptools 84.2.1, wheel 0.48.0:

| Fixture | Build / install exit | Valid RECORD rows | Function exit | Required resource review |
| --- | --- | ---: | ---: | --- |
| Data omitted | 0 / 0 | 5 | 1 | missing |
| Data included | 0 / 0 | 6 | 0 | matched |

Both archives have internally consistent RECORD lists and matching
hashes. The first wheel lacks an independently required file;
the installed function raises FileNotFoundError. This is ordinary
configuration-dependent package assembly, not a pip vulnerability.

## Check an independent resource contract

The source-only read-only checker accepts an explicit small JSON object
mapping archive-relative resource names to independently approved
lowercase SHA-256 hashes, or null for a nonempty-resource requirement.
For the fictional fixture:

```json
{"receiptfixture/data/schema.json": null}
```

```sh
python examples/wheel_resource_review.py package.whl resources.json
```

Exit 0: every declared resource check matched. Exit 1: missing,
ambiguous, nonregular, empty, or different hash. Exit 2: comparison
unavailable. The contract is independent of the wheel's RECORD file.
This optional checker does not authenticate the sender, install or
execute the inspected wheel, extract any archive paths, verify all
RECORD entries, check dependencies or test runtime correctness. It
is intended for trusted small package artifacts. It checks up to 500
declared resources (16 MiB per selected resource, 64 MiB total), never
rewrites the archived files, and emits path statuses only. Use a
runtime smoke test for the real feature as well.

Run the pure archive contract tests using
`python -m unittest discover -s tests -p test_wheel_resource_review.py -v`.
The real build/installation replay is a separate opt-in check.
