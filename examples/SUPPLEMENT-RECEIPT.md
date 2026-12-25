# First transfer + separate supplement: reconcile what the register calls for

A recent Beijing [construction-archive notice](https://ghzrzyw.beijing.gov.cn/zhengwuxinxi/zcwj/gfxwj/202612/t20261224_5014975.html)
(京规自发〔2026〕409号, published December 24, 2026, effective
April 1, 2027) distinguishes the initial transfer and the separately
assembled supplement. This example addresses a practical **internal
document-control** check, not the official intake procedure. The
notice does not specify these technical fields or require this tool.

Use a trusted PackReceipt manifest of the original packet and an
independently approved, complete list of supplement revisions and
their exact file digests. Never derive the expected list from the
folder you want to verify. The tool also requires a human-confirmed
observed register mapping each staged file to its document ID and
revision; it does not infer either from file names or drawing contents.

```sh
python -m examples.supplement_receipt first-receipt.json first-folder approved.json observed.json supplement-folder
python -m unittest discover -s tests -p test_supplement_receipt.py -v
```

The two registers use one shared scope (e.g. an internal project
identifier) and the lowercase SHA-256 of the saved **first receipt JSON
file**, including its exact bytes. The first JSON receipt is generated
by `python -m packreceipt scan first-folder --out first-receipt.json`
before the supplement is assembled. Store it outside both scanned roots
in a trusted location and do not regenerate it from the current folder.

Approved register shape:

```
{"scope": "job-17", "first_receipt_sha256": "<64 hex>",
 "rows": [{"id": "A101", "revision": "r2", "sha256": "<approved-file SHA-256>"}]}
```

Observed register shape:

```
{"scope": "job-17", "first_receipt_sha256": "<same 64 hex>",
 "rows": [{"id": "A101", "revision": "r2", "path": "drawing-101.pdf"}]}
```

Replace placeholders with independently verified real digests; paths
are relative POSIX paths within the supplement folder. Separate non-nested
directories are required. The program scans both quiet folders through
PackReceipt's existing file receipt code. The supplement's actual hashes
are read from disk, not accepted from the observed register.

## Actual local fixture

The regression creates ordinary fictional text files in a temporary
directory, with three first-package files and exactly two supplement
files in every trial. All approved and observed register row counts are
two. Positive and negative controls:

| Case | First package | Supplement discrepancy |
| --- | --- | --- |
| Correct | Matches | None |
| Swapped ID | Matches | Missing A101, unexpected A102 |
| Wrong stated revision | Matches | A101 revision disagreement |
| Same stated revision, stale bytes | Matches | A101 hash disagreement |
| Duplicate ID | Matches | Duplicate A101, missing E001 |
| Silently overwrite first package | One modified | None |
| Unlisted physical file replaces listed path | Matches | Missing two.txt, unexpected file |

The test also verifies a restored baseline and rejects mismatched scope,
receipt digest and overlapping root. This is a local closed test and
not evidence that a real customer has paid for the workflow.

Exit 0 means all declared checks agree, 1 means review, 2 means invalid
input. IDs, paths and scope are reported; keep reports private. Do
not use this as authorization to replace the original delivery or
submit an archive. The tool cannot establish that the registers are
complete or approved, that the stated document ID truly describes a
file, or that a missing digest should be invented. It does not verify
electronic seals, legal acceptance, engineering correctness, or deadlines.
No file is changed; no archive upload or automatic merge is attempted.

## Public-document replay: same six files, different membership

The City of Atwater's public
[August 9, 2024 addendum](https://www.atwater.org/wp-content/uploads/2024/08/Draft-Addendum-No.1.pdf)
names six replacement drawing sheets, 9, 10, 11, 13, 14 and 15. We
independently checked these sheet numbers and the intervening sheet 12
against the title blocks of the city's
[separately published complete 17-page plan file](https://www.atwater.org/wp-content/uploads/2024/08/20240809_DOWNTOWN-PEDESTRIAN-IMPROVEMENT_PHASE-II.pdf).
This is a drawings-only subset, not the entire addendum or an actual
first archive transfer.

Download those two files as memo.pdf and revised.pdf, then run with
Poppler pdfseparate installed:

```sh
python -m examples.atwater_supplement_replay memo.pdf revised.pdf
```

The script verifies both pinned source hashes, splits individual pages
into a temporary reference folder, and hashes the chosen six local
copies **before** preparing a separate candidate supplement. The
unchanged memo is the frozen reference packet for this experiment.
The approved register is a local test oracle derived from the published
list and these exact derived copies, not an official approved register
or evidence that a derivative preserves an electronic signature.

Actual Poppler 25.03.0 replay, all cases retaining six supplement files
and six register rows:

| Simulated local handoff | Result |
| --- | --- |
| Correct six | Match |
| Sheet 12 substituted for 14, correctly labelled | Missing 14, unexpected 12 |
| Sheet 12 substituted under sheet 14's label | Wrong bytes for 14 |
| Frozen memo copy replaced, supplement correct | First packet changed |
| Restore original reference and correct six | Match |

No actual bid or official filing was made, no original PDF was changed,
and no drawings, title-block crops, or derivative PDF files are included
in this repository. The test is about document selection and byte
identity, not design, signature validity or archival compliance.
