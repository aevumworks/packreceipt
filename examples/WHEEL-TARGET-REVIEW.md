# Did pip update the target directory or just report success?

Real pip 26.3 installations of [idna 3.9](https://pypi.org/project/idna/3.9/)
and [idna 3.10](https://pypi.org/project/idna/3.10/) into disposable local
directories, offline, no dependency resolution or package imports.
Pinned public wheel artifact hashes are in
[public-target-wheel-pins.json](public-target-wheel-pins.json).

| Target operation | Exit | Approved 3.10 package files | Metadata versions | Receipt |
| --- | ---: | ---: | --- | --- |
| Fresh 3.10 install | 0 | 9/9 | 3.10 | match |
| 3.9, then 3.10 without upgrade | 0 | 5/9 | 3.9 and 3.10 | mismatch |
| 3.9, then 3.10 with --upgrade | 0 | 9/9 | 3.9 and 3.10 | mismatch |

Each pip call reports successful installation. The non-upgrade call warns
that the target package directory exists. In the second case four source/data
files remain from 3.9; in the third the payload is correct but duplicate
distribution metadata remains. This does not imply that normal virtualenv
pip installation is broken, or that idna is defective.

Use an independently pinned universal pure-Python wheel and a trusted,
settled target directory:

```sh
python -S -B -m packreceipt wheel-target-review idna-3.10-py3-none-any.whl ./target --require-approved-sha256 946d195a0d259cbba61165e88e65941f16e9b36ea6ddb97f00452bae8b1287d3
```

Exit 0: all direct wheel payload and metadata files (except rewritten
RECORD) match and exactly the expected same-name .dist-info roster is present.
Exit 1: missing or changed approved files or different same-name roster.
Exit 2: malformed, unsupported, linked or unpinned inputs. This is **not**
a full environment audit: no legacy egg metadata, arbitrary extra payload
inventory, path hooks, dependencies, native wheels, remapping, script
generation, concurrent mutation, or actual package import is covered.
The tool never repairs or deletes a target. For reproducible deployment,
build a new target directory and verify it before selecting it.

Native replay (pip 26.3 and two exact local wheel files):
```sh
python -B -m examples.public_target_wheel_replay ./wheelhouse
```
[Observed three-case receipt](public-target-wheel-observed.json).
