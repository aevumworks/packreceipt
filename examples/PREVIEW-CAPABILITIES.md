# Original portable release versus development source

Choose the capabilities in the version you actually run. The published
v0.1.0 remains unchanged. In particular, **do not use its `--force`
option to replace an existing output**, and prefer corrected development
source for externally supplied manifests. See the README compatibility
notice. No new release is implied by a development build.

The actual original 12,101-byte [published zipapp](https://github.com/aevumworks/packreceipt/releases/download/v0.1.0/packreceipt-0.1.0.pyz)
was independently downloaded; SHA-256
`105364d30dbccdd7630d28ac443abd8e2a3ee1f99a4ae3466207dda99ab922d8`.
A new development zipapp built from
[a07f0ca](https://github.com/aevumworks/packreceipt/tree/a07f0cae52b535d61e9d040470b465870e2514d0)
reported `PackReceipt 0.1.1.dev0` and SHA-256
`508292a2e4c21539a9c1390692681f1a11cec290da8a4c3466874619678902ca`.
Both were executed via isolated Python 3.12.16 on Linux, outside either
checkout, on invented files and new output paths.

| Actual CLI scenario | Released 0.1.0 | Development source |
| --- | ---: | ---: |
| Scan / complete verify | 0 / 0 | 0 / 0 |
| Same-size changed content | 1 | 1 |
| Compact changed report | 2 (unsupported) | 1 |
| Independently approved receipt pin | 2 (unsupported) | 0 |
| Wrong receipt pin | 2 (unsupported) | 2 (rejected) |
| Self-contained demo | 2 (unsupported) | 0 |
| Windows reserved-name manifest review | 2 (unsupported) | 1 (finding) |
| Case-collision manifest review | 2 (unsupported) | 1 (finding) |
| Duplicate JSON manifest member | 0 (ambiguous accepted) | 2 (rejected) |

The compact output contains just the one changed row. The duplicate
test adds a repeated `files` member to the synthetic receipt;
the old parser accepts and writes a report, whereas the development
parser refuses it without writing a report. The test never exercises
the old forced-output replacement risk, creates reserved host file
names, or modifies any real delivery. Sender and approved receipt
bytes were unchanged.

To repeat, obtain trusted local copies of the fixed release and a newly
built development zipapp. From the current source checkout:

```sh
python scripts/build_release.py --out-dir dev-build
python examples/preview_capability_replay.py dev-build/packreceipt-0.1.1.dev0.pyz --original /path/to/packreceipt-0.1.0.pyz
```

The original artifact's digest is required. Omitting `--original`
runs only the development controls; no network download is performed
by the script. Offline CI reproduces that development half on the
actual built portable app. No claim of authenticity for arbitrary
replacement packages, general filesystem safety, or a new published
version.
