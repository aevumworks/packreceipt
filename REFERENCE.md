# PackReceipt

Check what changed in a delivery folder, then verify what arrived.

PackReceipt reads ordinary folders and creates SHA-256 manifests. Compare two versions or check a received folder against the sender's receipt. The result is a self-contained HTML report with path search, status filters, expandable hashes and a print view. Nothing is uploaded; source files are read, never rewritten.

Large manifest comparison uses status buckets and one path sort per bucket. The [synthetic comparison benchmark](examples/manifest_compare_benchmark.py) checks complete report digests across identical, mixed and ambiguous deliveries, including reordered inputs. It records comparison-only CPU time and extra Python allocation peak; file hashing and input validation are not timed.

The current development report shows literal escapes for filename control characters (for example `\r` versus `\n`), so distinct paths stay distinct after HTML parsing. [Search replay](examples/SEARCH-REPLAY.md); the JSON receipt preserves the original exact paths.

**[Start here: download the tested development trial (ZIP)](https://github.com/aevumworks/packreceipt/archive/369622d8e7e48cf8b57bb6914da1acf786f7a1de.zip)** · [中文说明](README.zh-CN.md) · [Latest development source](https://github.com/aevumworks/packreceipt/archive/refs/heads/main.zip)


> **Published v0.1.0 compatibility notice (2026-12-26).** The downloaded
> portable v0.1.0 was independently verified to overwrite a linked input
> when forced to replace an existing hard-linked output, and to accept
> ambiguous duplicate-member JSON manifests. The current development
> source includes the [output protection fix](https://github.com/aevumworks/packreceipt/commit/6b93da6142902ca90a5e91c493557d6d6b5ed7a6)
> and [unique manifest member check](https://github.com/aevumworks/packreceipt/commit/8743333215ec9e068ecb3064bcc9c40a448a9b48);
> both were checked in a fresh local development zipapp and cross-platform CI.
> See the [native original-vs-development capability matrix](examples/PREVIEW-CAPABILITIES.md).
> Until a new release is available, use **new output filenames without
> `--force`** with v0.1.0, and prefer the corrected source for verification
> of externally generated manifests. The [legacy v0.1.0 download](https://github.com/aevumworks/packreceipt/releases/tag/v0.1.0) is unchanged.

## Verify an updated pip target

[Native pip target receipt](examples/WHEEL-TARGET-REVIEW.md) (`packreceipt wheel-target-review`): all three real idna installs report success; only a clean target has both matching payload and a single approved metadata version. Read-only and dependency-free. An actual Google shared-namespace update also loses 731 GenAI files while metadata survives; `packreceipt pip-target-review` verifies the entire pinned wheel set in one gate.

## Check the actual prompt before model inference

[Tokenizer output capability review](examples/TOKENIZER-CAPABILITY-REVIEW.md): exact IDs can coexist with unavailable source spans or incomplete document windows; compare a separately pinned capability contract.

[Qwen3 prompt contract replay](examples/PROMPT-CONTRACT-REPLAY.md): identical tokenizer artifacts, but omitted or string-valued thinking flags change the rendered token sequence. Three approved and nine negative fictional controls use actual Transformers 4.57.1, without weights or inference. The dependency-free `packreceipt chat-token-review approved.json observed.json --require-approved-sha256 SHA256` command now also accepts the separately captured receipts in source, portable and installed forms.

## Six delivery checks in one local trial (no installation)

Requires Python 3.10+. [Download the pinned, tested source ZIP](https://github.com/aevumworks/packreceipt/archive/369622d8e7e48cf8b57bb6914da1acf786f7a1de.zip), extract it and open a terminal in the extracted project root. Run:

```sh
python -S -B -m examples.try_receipts
```

For the current development CLI, `python -S -B -m packreceipt --help` groups all commands by task, starting with folder deliveries. Command-specific help is unchanged in option coverage.

Look for `"trial_ok": true`, `"all_receipts_exercised": true` and `"verdict_count": 17`.
Six receipt groups use invented files only, with no network or third-party dependencies.
SQLite 3.37+ is required for the foreign-key group; older bundled SQLite versions explicitly
report that group in `skipped` and execute the other 14 verdicts. Intentional mismatches
exit 1 inside the trial; the trial itself exits 0 when all executed outcomes agree.

| You need to know | Command | Trial catches |
| --- | --- | --- |
| Did the delivered folder change? | `scan` / `verify` | same-size changed file, missing file |
| Does a wheel match compatibility, RECORD and independently approved dependencies? | `wheel-review` / `wheel-dependency-contract` | RECORD passes but platform tag differs or required dependency disappears |
| Could a pinned npm lockfile contain root bin-name collisions? | `npm-bin-lock-review` | potential collision before installation |
| Does an installed npm bin link select the approved direct dependency? | `npm-bin-review` | successful install, wrong executable |
| Does an npm package select the approved export file? | `npm-export-review` | existing but wrong module target |
| Does a settled SQLite file retain approved foreign keys and valid references? | `sqlite-fk-review` | integrity OK but orphan or missing constraint |
| Did a repacked GLB preserve ordered local triangle positions? | `gltf-triangle-review` | same bounds but reversed winding |
| Did a default morph pose survive? | `gltf-triangle-review --default-morph-pose` | same BIN, wrong node weight; baked equivalent passes |

[Cross-platform source CI](https://github.com/aevumworks/packreceipt/actions/runs/52175293849). I independently downloaded this exact archive (SHA-256 `37801be3fd4544b0a0b8021c8ef64e2bb3599bbdda86de000a22d2eb2a500672`) and executed all 17 verdicts using Python 3.12.16. This is a development snapshot, not a new release.

The trial is a source-only introduction; it creates and deletes its own temporary fixtures and does not install or execute package contents. These specific receipt commands are included in *current development* source and locally built zipapps/wheels, not the published v0.1.0. See the individual guides for exact scopes and real native calibration.

## Check install-time library ownership in one command

A separate source-only trial is available in the [current development ZIP](https://github.com/aevumworks/packreceipt/archive/refs/heads/main.zip).
It needs Python 3.10+, no pip, dependencies, or network.

```sh
python -S -B -m examples.try_wheel_ownership
```

Look for `"trial_ok": true` and `"verdict_count": 18`. The fictional
wheels demonstrate good distinct paths, different-byte and same-byte
ownership collisions, and substituted or unapproved inputs. Two individually
valid wheels and a matching plan can still fail the final library
projection. This quick trial uses invented plan evidence, not a live pip
resolver; the [native pip and actual OpenCV artifact replays](examples/WHEEL-SPREAD-REVIEW.md)
are separate. Use current development source, not the legacy release.

![Real report from the original synthetic exhibition-design demo](docs/preview.png)

## Try it without your own files (development source)

[Download the current development source ZIP](https://github.com/aevumworks/packreceipt/archive/refs/heads/main.zip) and extract it into a clean folder. Open a terminal in the extracted project root and run:

```sh
python -S -B -m packreceipt demo
```

Look for `"demo_ok": true`. The three actual scan/verify controls return
0 (complete), 1 (same-size wrong revision), and 1 (wrong revision plus
missing asset). The sender stays unchanged; only invented temporary
files are created and cleaned up. No network or installation is needed.
The same `demo` command works in a newly built development zipapp; the
published v0.1.0 download does not contain this command.

The development source at
[9558f13](https://github.com/aevumworks/packreceipt/tree/9558f13966308f193424702321ef407ea4c1f449)
was independently rebuilt from a clean Git checkout and an actual
downloaded GitHub source ZIP. With CPython 3.12.16 and
`SOURCE_DATE_EPOCH=1700000000`, both produced byte-identical zipapps,
source bundles, and staged wheels. The installed wheel (offline,
no dependencies, clean virtual environment), zipapp in isolated
Python mode, and extracted source produced byte-identical demo JSON.
The installed wheel also refused duplicate manifest members and an
existing linked output without changing the input. This verifies
a specific development source, not a new published package.


## Inspect macOS microphone release declarations

[Exact Linger 0.2.9 DMG and update archive replay](examples/MACOS-MIC-ENTITLEMENT-REVIEW.md): main app and four helper executables all declare XML audio input under Hardened Runtime; 10/10 selected executable and plist bytes match across release containers. The read-only metadata tool distinguishes installed release evidence from source entitlements; it does not validate code signatures or Mac permissions.

## Check explicit npm export bindings before releasing a package

[Declared local pip origin receipt](examples/PIP-ORIGIN-REVIEW.md) distinguishes five same-name/version installation declarations without importing packages.

[Explicit pip root/extra intent receipt](examples/PIP-INTENT-REVIEW.md) distinguishes five actual offline plans with identical wheel identities but different requested features.

[Native npm pack/install export receipt](examples/NPM-EXPORT-REVIEW.md) (`packreceipt npm-export-review package.tgz approved-exports.json` in source, portable or installed CLI): four original tarballs all install successfully, but one omits a required CommonJS target, one changes require resolution through condition order, and one points a feature at the wrong existing module. Read-only check against independently approved target paths and hashes; no package execution for the review itself. Four real checksum-pinned npm packages calibrate eight source-matched selected targets without executing third-party code. An explicit browser-import approval also catches wrong/missing esbuild browser bindings while Node import succeeds.

## Review a Python wheel before installing it (current development source)

The read-only command checks exact file coverage, supported SHA-2 digests,
declared lengths and filename versus internal compatibility tags together.
It optionally checks a strict universal policy and independently approved
console-script bindings. It does not install, import or execute the wheel.

```sh
python -S -B -m packreceipt wheel-review path/to/package.whl
python -S -B -m packreceipt wheel-review path/to/package.whl --require-universal --console-contract approved.json
```

The same command is available in a freshly built development zipapp and
installed development wheel, not the published v0.1.0. Exit 0 means the
requested checks agree, 1 means a difference, 2 means unavailable evidence.
The SHA-256 of the reviewed artifact is included in the JSON output.
A passing receipt does not prove the code is safe or runs on a platform.
See [the native tests and real public artifacts](examples/WHEEL-TAG-REVIEW.md).
The optional [ELF64 machine header check](examples/WHEEL-TAG-REVIEW.md#optional-linux-elf-machine-header-verification) independently detects a Linux x86_64/AArch64 mislabelled binary even if RECORD, tags and pip dry-run all pass.
Try it offline before inspecting your own files: `python -S -B -m examples.try_elf_machine` (16 CLI verdicts, eight non-executable artificial wheel-shaped packages).
Use the [current development source ZIP](https://github.com/aevumworks/packreceipt/archive/refs/heads/main.zip) or a current Git checkout for this new command.

## Use the tested development source

Requires **Python 3.10+**. No third-party packages, account, server or
installation step. Run from the extracted trusted project root; the example
folder and receipt names below are placeholders for your own paths. Quote
paths containing spaces. On Windows, use `py` instead of `python` if that
is your Python launcher. `-S -B` avoids site initialization and bytecode
caches; this is not a sandbox.

```sh
# Sender: save the receipt OUTSIDE the folder being scanned.
python -S -B -m packreceipt scan ./delivery --out ./delivery-receipt.json

# Recipient: check the received folder and open received.html.
python -S -B -m packreceipt verify ./delivery-receipt.json ./received --html ./received.html
```

For a revision, save a second receipt and compare the two:

```sh
python -S -B -m packreceipt scan ./delivery-v2 --out ./v2.json --label "Exhibition v2"
python -S -B -m packreceipt compare ./delivery-receipt.json ./v2.json --html ./changes.html --json ./changes.json
```

Open the `.html` directly in a browser. The native verifier needs Python; a recipient can **read a generated report** in a browser. For small folders, the development source also includes a [no-install local browser preview](examples/BROWSER-FOLDER-REVIEW.md) for the exact paths and bytes exposed by the picker (not a complete filesystem verification). Use `--lang zh` for Chinese reports; English is the default. Existing output files are refused unless you pass `--force`. In the current development source (not v0.1.0), replacement requires a single hard link; use a new output path if the existing output has another name or its link count cannot establish that. Output directories must already exist.

The [earlier pinned source ZIP](https://github.com/aevumworks/packreceipt/archive/bdf1161c17e9ffe0c4a6d83415733111b631c351.zip) (revision `bdf1161`, 351,183 bytes,
SHA-256 `84fd2105ca4f002f9dfb3dece2696bda6bab1db6dee370e1337708edd95a9efc`)
was actually extracted and run with the standard-library demo and all 28
core PackReceipt tests (including the linked-output and duplicate-JSON
controls). Two separate fictional folders with Chinese names containing
spaces produced exit 0 for an unchanged delivery and exit 1 for a same-size
wrong revision; both generated Chinese HTML reports. [Three CI groups](https://github.com/aevumworks/packreceipt/actions/runs/52083113545)
passed on the tested revision. No new release binary has been published.
Full examples are in [the Chinese guide](README.zh-CN.md).

For the current source development build, install in a Python virtual
environment if you prefer a console command:

```sh
python -m pip install .
packreceipt scan ./delivery --out ./delivery-receipt.json
packreceipt verify ./delivery-receipt.json ./received --html ./received.html --lang zh
```

The console entry point has no runtime dependencies; the CSS and
JavaScript needed for the self-contained report are included in the
wheel. The source build is labeled `0.1.1.dev0`; the published
v0.1.0 zipapp and release assets remain unchanged. No PyPI release is
implied. The build step may need setuptools if it is not installed.
Locally, CPython 3.12 built a wheel, installed it into a
clean environment without an index and verified successful and mismatched
deliveries using Chinese paths and the installed command. A separate
[required-resource review](examples/WHEEL-RESOURCE-REVIEW.md) checked the
exact source CSS and JS digests against that wheel; removing CSS from a
local control archive correctly failed. The original wheel is unchanged.
The [Gitlink archive replay](examples/GITLINK-ARCHIVE-REPLAY.md)
shows why a present submodule directory and matching total byte count
do not prove that the pinned child source was delivered.
The [LFS payload review](examples/LFS-PAYLOAD-REVIEW.md) compares a
trusted canonical Git LFS pointer against one received binary, without
fetching objects or relying on a filename.

Large full HTML reports in development source are now rendered into a
temporary binary spool, one file row at a time. The compatibility
`render(...)` API still returns the complete string, while the CLI copies
the completed UTF-8 spool only after HTML and any requested JSON have
been encoded successfully. Existing exclusive-output and replacement
checks remain in force. A late encoding failure leaves both destination
files untouched; actual output I/O can still fail. The spool requires
temporary disk capacity roughly equal to the HTML file; comparison rows,
ambiguity panels and optional JSON still use memory.

A local Python 3.12.16 benchmark with 50,000 invented mixed unchanged/
modified Unicode paths produced 47,338,898 identical HTML bytes (a fixed report timestamp).
Additional traced Python allocations during rendering (result already
allocated, excludes OS buffers and total RSS) fell from 269,232,985 to
140,123 bytes (about 99.95% lower); one measured elapsed time fell from
11.39 to 5.46 seconds including spool hashing. It is not a general end-to-end
throughput or memory claim. Repeat it by obtaining the trusted baseline
`packreceipt/report.py` at development commit
`d47943789deabce710cdb4e8170583ece1282cf1` in a separate directory,
then from this checkout run:

```sh
python examples/report_stream_benchmark.py /path/to/baseline/report.py 50000
```

For large deliveries, the current source also supports a compact HTML view:

```sh
python -m packreceipt compare ./delivery-receipt.json ./v2.json --html ./changes-only.html --json ./changes.json --changes-only
```

The same flag works with `verify`. It omits unchanged file rows only from
the HTML and explicitly reports the omitted count. All summary counts,
exit codes, comparison logic and optional JSON rows are preserved.
On synthetic 20,000-file manifests with three changes, the actual CLI
produced 16,952,173-byte full HTML versus 13,875-byte compact HTML;
20,001 versus three listed rows, with equivalent JSON reports apart
from report timestamps. This is output-size evidence, not a browser
performance benchmark. The released v0.1.0 zipapp is unchanged.

### Exit codes

| Code | Meaning |
| --- | --- |
| `0` | Scan completed, or compared folders match exactly by relative path and bytes |
| `1` | Comparison / verification completed and found differences; the report was written |
| `2` | Invalid input or an I/O error; inspect stderr and do not treat the operation as a pass |

Differences are normal when comparing intentional revisions. A content-identical file at a different path **still fails delivery verification**.

## Why use a receipt if CI already checks artifact digests?

In a [real GitHub Actions handoff](https://github.com/aevumworks/packreceipt/actions/runs/51695842193) on December 25, 2026, a synthetic report required three files: `report.html`, `assets/theme.css` and `.report-index`. With pinned upload-artifact v7.0.2 and download-artifact v8.0.2, all three uploads/downloads passed native SHA-256 verification, but only one matched the intended delivery:

| Upload selection | Files uploaded | PackReceipt verification |
| --- | ---: | --- |
| Default (hidden files excluded) | 2 | Exit 1: one missing |
| Complete synthetic payload | 3 | Exit 0: exact match |
| Complete payload, parent directory as root | 3 | Exit 1: three changed paths |

The native digest protects the bytes that were actually uploaded. A sender receipt also checks the intended relative paths and bytes. First check an independent required-file list, then scan the prepared delivery directory and transmit its receipt separately. Verify the downloaded directory against that receipt. The [reproducible workflow](https://github.com/aevumworks/packreceipt/blob/e47a7700206426cd035556b0852348aa8823cbe0/.github/workflows/artifact-handoff.yml) uses invented files only; do not enable hidden-file uploads on an entire workspace. This is expected artifact-selection behavior, not a GitHub integrity bug.

### Keep artifact namespaces when file names overlap

Independent build jobs often produce the same basename (for example,
`report.json`). GitHub's [download-artifact #395](https://github.com/actions/download-artifact/issues/395)
and [#298](https://github.com/actions/download-artifact/issues/298)
report collisions with `merge-multiple: true` in older action versions.

Prefer namespace-preserving downloads (`merge-multiple: false`) when
files are logically separate. Scan the intended tree with artifact-name
directories and verify that same tree after downloading. An accepted
archive digest is not a guarantee that all files survive flattening.
The [synthetic merge workflow](.github/workflows/artifact-merge-handoff.yml)
pins upload v7.0.2 and download v8.0.2. In the [observed hosted run on
December 26, 2026](https://github.com/aevumworks/packreceipt/actions/runs/51970500644),
two distinct 25-byte reports were uploaded. Both archive SHA-256 digests
matched on both download attempts, and both download steps succeeded:

| Receiver layout | Delivered files | PackReceipt |
| --- | ---: | --- |
| Separate artifact namespaces | 2 | Exit 0, two unchanged |
| Shared directory (`merge-multiple: true`) | 1 | Exit 1, one moved and one removed |

The surviving `report.json` in this run was byte-identical to the `other`
artifact's report. This demonstrates loss of one intended file, **not**
corrupted bytes or a guarantee of which file wins. Local oracle controls
also reject either surviving original and unexpected replacement bytes.

### Validate recovered whole input groups before packaging

The [BatchReceipt × PackReceipt recovery handoff replay](examples/RECOVERY-HANDOFF.md)
uses a separately reviewed selected-source byte manifest, not a manifest
of an already assembled directory. Four actual ZIP controls show a
valid but stale JSON can pass the semantic check and naive transport
receipt if copied before freezing. Independently compare the intended
whole groups to the proposed assembly before delivery.

### Model checkpoints: verify tensor-to-shard delivery

A [native safetensors shard review](examples/SAFETENSORS-SHARD-REVIEW.md)
checks an approved model index against the actual shard metadata. Identical
file counts, sizes and global tensor names can hide incorrect shard assignments.
No model inference or GPU is needed.
The [end-to-end checkpoint delivery replay](examples/CHECKPOINT-DELIVERY-REPLAY.md)
combines index membership, tensor schema and pinned byte acceptance.

### Media exports: approve the intended output before freezing delivery

The [three-repository media handoff replay](examples/MEDIA-HANDOFF-REPLAY.md)
uses actual FFmpeg subtitle and WAV cue controls. A candidate's own receipt
passes even when a font or editing marker was lost before transfer.
The [direct glTF resource manifest review](examples/GLTF-RESOURCE-MANIFEST-REVIEW.md) compares approved JSON, external buffers and images against a pinned receipt without fetching URI targets. In the native Blender 4.3.2 replay an unchanged glTF imported successfully with missing image data or substituted resources; only the intact three-file package matched. This is a scoped source-tree receipt, not a renderer or glTF validator. [Optional GLB mode](examples/GLTF-RESOURCE-MANIFEST-REVIEW.md#binary-gltf-can-still-depend-on-external-images) streams the full approved binary file and checks direct external dependencies; a successful native import does not prove the standalone delivery is complete.

The [named-material variant replay](examples/GLTF-VARIANT-REPLAY.md) exercises the actual Blender variant selector on an original three-swatch fixture: the default stays correct while two variant materials are swapped, whereas consistent reindexing preserves named selection. This scoped demonstration does not change extension admission or attest appearance.

The [default scene replay](examples/GLTF-DEFAULT-SCENE-REPLAY.md) tests real three.js r182 object selection: complete embedded geometry can be transferred intact yet open the wrong declared scene. A consistent scene reorder preserves the intended selection, while a missing declaration remains unverified for the explicit-default fixture contract. No renderer or universal scene identity claim.

The [direct SVG image manifest review](examples/SVG-IMAGE-MANIFEST-REVIEW.md)
checks the approved SVG and linked image paths against a pinned approval receipt,
without fetching image URIs.

### Electronic books: review ordered chapter references independently

The [EPUB spine receipt](examples/EPUB-SPINE-REVIEW.md) compares ordered
resolved local chapter member paths and linear declarations. Six native Pandoc
controls retain complete ZIP inventories but four read reordered, repeated or
omitted chapters. Consistent manifest ID renaming passes. This is a scoped
read-only declaration comparison, not general EPUB compliance or rendering. The separate [EPUB navigation receipt](examples/EPUB-NAVIGATION-REVIEW.md) checks modern TOC and referenced legacy NCX labels and local destinations independently. Native Pandoc controls preserve the entire chapter body and spine while navigation links differ.

## Verify against the independently approved receipt bytes

The current development source supports an optional receiver-side pin:

```sh
python -m packreceipt verify ./delivery-receipt.json ./received --html ./received.html --json ./received.json --require-manifest-sha256 <approved-64-lowercase-hex-digest>
```

Obtain the SHA-256 from an independent, trusted approval record, not merely
from the same receipt that arrived. The pin checks the exact input bytes
before scanning and uses those same loaded bytes for JSON parsing. A wrong
pin exits 2 without producing or replacing report files; a correct pin does
not excuse missing or changed payloads (exit 1). The HTML and JSON report
record the verified digest for an accepted receipt. When the flag is absent,
the existing behavior is unchanged.

A real local CLI regression used two valid receipts for different revisions
of an equal-length JSON file: the stale matching receipt passed unpinned,
the approved digest rejected that stale receipt, the approved receipt
reported the wrong payload, and the correct payload passed. Adding a BOM
to otherwise equivalent manifest JSON also fails the exact-byte pin.
This is an explicit identity check, not a digital signature, sender
authentication, or atomic filesystem snapshot. It is not in v0.1.0.

## What the report means

- **Modified:** same relative path, different SHA-256 or byte count.
- **Same-content move:** one unmatched old path and one unmatched new path have identical SHA-256 and size. This is a candidate pairing, not proof that a rename occurred.
- **Added / removed:** unmatched paths. If repeated content leaves multiple possible pairings, files stay added / removed; no arbitrary move is invented.
- **Unchanged:** the relative path, size and SHA-256 match.

Same paths are matched first. If `a` changes and a copy of its old content appears at `b`, the report shows modified `a` and added `b`.

## Try a complete example

The example is **original synthetic data**, not a customer case. It creates editable SVG posters, text and a color palette, then deliberately changes content, moves a symbol, removes a draft and adds a caption. A simulated received package also has an old poster, a missing guide and an extra note.

```sh
python examples/create_demo.py examples/demo
```

The output directory must not already exist. Open these generated files:

- `examples/demo/comparison.html`: 2 modified, 1 same-content move, 1 added, 1 removed, 3 unchanged.
- `examples/demo/verification-failed.html`: 1 modified, 1 added, 1 removed, 5 unchanged.
- `examples/demo/verification-passed.html`: all 7 files match after the example package is corrected.
- `examples/demo/comparison-en.html`: the same version comparison in English.

The published v0.1.0 release ZIP includes a ready-to-open demo. Current source builds deliberately omit locally generated demo output; use the command above to regenerate it from the included fixture script.
Use a new directory when extracting the trusted release archive:

```sh
python -m zipfile -e packreceipt-0.1.0.zip packreceipt-extracted
```

This preserves all 53 file paths in the actual downloaded v0.1.0 ZIP on
Linux x86_64 (CPython 3.12.16). The same byte-identical archive extracted by
one Debian Info-ZIP UnZip 6.00 build under `C.UTF-8` produced different
names for all 28 non-ASCII paths. The ZIP has UTF-8 name flags; this is
an observed extractor-specific result, not a claim about every `unzip`.
The Python extraction matched the supplied receipt for all seven files of
the corrected example, and all 20 shipped tests passed on Linux. The
uncorrected example still reported one modified, one missing and one
extra file. The three downloaded asset digests also matched the GitHub
release metadata. No released ZIP or zipapp was changed.

Current source also rejects names/labels that cannot be encoded as UTF-8
(e.g. undecodable legacy filenames) before writing a receipt. It encodes
all requested report outputs before opening any of them. On the actual
mis-extracted demo, both scan and verify now exit 2 without creating an
empty output or overwriting an existing one, even with `--force`. It
does not rename files or provide atomic writes in the event of I/O errors.

## Optional: review cross-platform name aliases before delivery

The current source tree includes a conservative manifest-only portability
check (not part of the published v0.1.0 zipapp):

```sh
python -m packreceipt portability ./delivery-receipt.json
```

It groups each file path and its directory prefixes using
[Unicode canonical caseless matching](https://unicode.org/versions/Unicode16.0.0/core-spec/chapter-3/).
This catches distinct file names, differently spelled directory
prefixes, and file/directory conflicts under the chosen policy.
For example, `Art/cover.svg` and `art/logo.svg` have different full
paths but their parent names alias. The JSON on stdout lists the
original paths and file/directory kinds. Treat path names as private.

Exit 0 means no aliases under this policy, 1 means at least one group
needs review, and 2 means an invalid manifest. The check does not rename
anything, open a recipient disk, emulate Windows/macOS filename rules,
or certify every name as portable. Case-folding and normalization can
flag names a particular filesystem keeps distinct. The report includes
the host Unicode data version, and the original exact-byte verification
remains unchanged.

In an actual Linux synthetic 9-file folder, exact verification passed
while this check flagged 4 groups: two whole-file aliases, one directory
alias, and one file/directory alias. Whole-path-only comparison missed
the latter two. These are policy findings, not actual file loss on a
target system; no Windows/macOS write or extraction was tried.

A separate public historical asset case comes from [Speakr issue #144](https://github.com/murtaza-nasir/speakr/issues/144), which reported case-insensitive checkout trouble with two differently cased screenshot names. Fetching the two public files from [the reported revision](https://github.com/murtaza-nasir/speakr/tree/d658c14ce29f0a4294e536c9c1e9ea3d52f14975/docs/assets/images/screenshots) gave different actual byte lengths (180,859 and 230,314). In a local Linux folder containing only that pair, exact verification passed; portability review flagged one file-alias group. A separate one-file control passed both checks. We did not alter the upstream project, redistribute the screenshots, or reproduce the reporter's macOS checkout.

The separate [Windows name review](examples/WINDOWS-NAME-REVIEW.md)
checks common component naming restrictions before delivery, even when
exact manifest verification and Unicode alias review both pass. It
is a source-only read-only policy check, not a Windows filesystem test.

## Optional: review declared executable files on POSIX

For a source or CLI package, exact file bytes do not establish that
intended launchers retained their executable mode. The source-only
[owner-execute-bit review](examples/EXECUTABLE-REVIEW.md) checks an
explicit list of files without running them or changing permissions.

## Optional: review declared file identity after extraction

The [POSIX file identity review](examples/FILE-IDENTITY-REVIEW.md) checks
whether explicitly named file pairs are independent or refer to the same
file. Two byte-identical deliveries can have different edit behavior.

## Optional: review reported sparse-file allocation on Linux

The [allocation budget review](examples/ALLOCATION-REVIEW.md) checks named
files after extraction; byte equality and compressed archive length do not
establish recipient file allocation. Reports Linux filesystem block counts,
not physical-storage or billing guarantees.

## Optional: preserve the first packet while checking a supplement

The [supplement-register check](examples/SUPPLEMENT-RECEIPT.md) compares
a frozen first packet, an independently approved complete change register,
and the separately staged supplement. It distinguishes wrong membership,
revision, bytes and an altered original even when file counts match.
It does not infer approval or file identity from names.

## Optional: compare a trusted ZIP without extracting it

The [ONNX external range review](examples/ONNX-EXTERNAL-RANGE-REVIEW.md) verifies
explicit selected weight bytes against an approved identical graph without
executing the delivered model. A native CPU replay shows why a successful
checker can miss changed or truncated external weight ranges. The [public graph
preflight](examples/ONNX-EXTERNAL-RANGE-REVIEW.md#actual-public-model-graph-metadata-before-external-payload-download)
checks pinned Qwen and Llama graph declarations without downloading the
external weights, including a two-shard FP16 model and Q4 storage tensors.

The [NPZ namespace review](examples/NPZ-NAMESPACE-REVIEW.md) demonstrates a
real NumPy writer/reader alias collision with two distinct stored arrays,
and offers a bounded member-name preflight without loading array payloads.

The [ZIP manifest review](examples/ZIP-MANIFEST-REVIEW.md) compares
ordinary member paths and bytes against an independently approved
folder receipt. Valid internal CRCs do not establish delivery
completeness; the example refuses ambiguous duplicate membership.
An explicit root-prefix comparison and separately pinned Git tree
check verified all 114 ordinary files of the actual BatchReceipt
beta.2 GitHub source ZIP without extraction.

The [tar/gzip transport replay](examples/TAR-TRANSPORT-REPLAY.md)
separately demonstrates three different compressed checksums for one
byte-identical tar stream and 71 matching pinned Git file blobs.
Keep the exact transport receipt and source-member receipt distinct.
The optional source-only [tar.gz member check](examples/TAR-TRANSPORT-REPLAY.md#compare-ordinary-targz-members-with-an-independent-receipt)
now verifies all 114 source files in the independent BatchReceipt beta.2
GitHub tar.gz; use the same approved manifest, not a manifest inferred
from the received archive.

## SQLite delivery: integrity does not establish the approved foreign-key contract

[Read-only foreign-key receipt](examples/SQLITE-FK-REVIEW.md) (source, portable or installed CLI: `packreceipt sqlite-fk-review received.db approved.json`): native SQLite reports integrity OK in four databases with equal row counts. An orphan, missing constraint and changed delete action require separate rejection. Two additional composite-key controls agree on row validity but differ in the declared column pairing. No database changes or row values are emitted.

## SQLite packages: byte completeness is not database completeness

A database may have committed records outside its main file. In the
[synthetic SQLite WAL replay](examples/SQLITE-WAL-REPLAY.md), a byte-identical
copy of a main database file passes a receipt and SQLite integrity check,
yet lacks a committed row and contains a stale version. A database-native
backup retains all expected records. Use a complete, settled export
rather than interpreting a file receipt as proof of application state.

If externally referenced row IDs must remain stable through maintenance,
use the independent [SQLite rowid mapping review](examples/SQLITE-ROWID-REVIEW.md).

## Optional: classify line-ending-only changes

A byte receipt is deliberately strict, even when Git or an editor only
changes line endings. The [UTF-8 line-ending review](examples/LINE-ENDING-REVIEW.md)
keeps that strict receipt unchanged, and separately reports whether two
explicitly chosen text files become byte-identical after replacing CRLF
with LF. It does not infer language semantics or normalize other whitespace.

## Boundaries

This is byte-level checking for small-to-medium folder handoffs, useful for design files, model exports and asset bundles. It does not inspect the quality or format validity of a design/model, identify copyright, synchronize folders or repair files.

- Receipts contain relative file paths, byte sizes, hashes and a folder label. **File names can be sensitive**: inspect a receipt/report before sharing. Use `--label` to replace the default folder name. File contents and absolute source paths are not embedded.
- No signatures or sender authentication. A receipt supplied by an untrusted sender is not an attestation. Keep the original receipt from a trusted channel.
- Stop other programs from writing during a scan. Ordinary changes detected during traversal cause an error; this is **not an atomic filesystem snapshot** and is not designed for adversarial concurrent mutation.
- Symlinks, Windows junctions/reparse points and special files cause an explicit error. They are not silently omitted or followed. Linked input roots/ancestors are also refused.
- Empty directories, permissions, timestamps, extended attributes, NTFS alternate data streams and archive contents are outside scope. An archive is hashed as a single file.
- Hidden files are included. There are no default ignore patterns. File path comparisons are exact and case-sensitive, regardless of host platform.
- Every file is fully read in 1 MiB chunks; there is no metadata-only shortcut. Scans are sequential, and HTML reports render all entries; very large trees have not been performance-tested beyond the bounded physical-file replay below.
- Input manifests use the versioned PackReceipt JSON schema. Duplicate JSON object members (including escaped spellings of the same name) are rejected before a comparison report is written; no first- or last-value interpretation is assumed. This is not a BagIt implementation. For standards-based archival packages, consider [bagit-python](https://github.com/LibraryOfCongress/bagit-python).

## Validation and development

```sh
python -m unittest discover -s tests -v
python scripts/build_release.py
```

The release builder requires a **new** output directory. The default
`dist` must not exist; use `python scripts/build_release.py --out-dir dist-next`
for a separate build. Existing outputs are never overwritten. An incomplete
build remains in its attempt directory; choose another new directory.


v0.1.0 was actually checked on **Windows 11 (10.0.26200), CPython 3.14, Ego Lite / Chromium 156**. The 20 standard-library tests cover hashing, equal-size changes, Unicode paths, unique and ambiguous content matches, Windows junction rejection, changing files, invalid manifests, output protection and CLI pass/fail/error behavior. Browser checks cover search, filters, empty results, keyboard expansion, full hashes, the print action and desktop/narrow layouts. Desktop and emulated narrow screenshots were inspected; no physical phone or macOS runtime acceptance is claimed. A later **Linux x86_64 / CPython 3.12.16** check ran all 20 tests and independently downloaded and exercised the public v0.1.0 zipapp (no Linux browser check). See [validation notes](docs/VALIDATION.md).

### Reproducible source builds

The current source builder writes archive members in a fixed order with
fixed ZIP timestamps and ordinary file metadata. With the same included
file paths and bytes, Python/ZIP compression implementation, and build
settings, two checked-out copies now produce identical zipapp, source
bundle and checksum-list bytes, independently of source file mtimes.
The test builds two copies with intentionally different mtimes and runs
the actual zipapp's scan/verify commands. Before this change the two
identical-content copies differed in all three outputs; after the change
all three matched on the same Linux/Python toolchain. Cross-toolchain or
cross-platform binary equality is not claimed.

Git checkout newline conversion is a separate input to reproducibility.
At source snapshot `45390a91`, actual Git 2.56.1 on Linux with
`core.autocrlf=true` changed 56 of 57 portable application members and
577 of 615 source bundle members (including the nested application),
despite the same Git index and version. Both applications reported
`0.1.1.dev0`. The original LF ZIP application SHA-256 was
`5e616aa18b1ee10c4e89e028584f61a146d89a25cd27275eaa6796684b959fa9`;
the CRLF checkout produced
`cc9393e002bad2b36d2646bb33f53a6e73a38c50da8d3ba712da40e3169977ba`.
Repository attributes now pin ordinary text to LF and preserve byte-pinned
fixtures and PNGs. Real Git checkout tests compare every declared release
member before building the zipapp, source bundle and checksum file across
three checkout policies. The actual portable demos must also pass.
This is tested within each runner with its own compression implementation,
not a promise of identical compressed bytes across implementations.

`python -B -m unittest discover -s tests -p test_repro_build.py -k test_release_checkout_line_endings`
requires a Git checkout and Git executable; it is skipped in an extracted
source bundle, whose already-stored bytes are checked separately.

Local builds from the current source are not the published v0.1.0
release artifacts, even if the local filenames match. Do not replace
or redistribute an existing release under the same version.

## License and provenance

MIT. All shipped implementation and synthetic example artwork/text were created for this project by Aevum. No third-party runtime code, fonts or images are bundled. The existing BagIt ecosystem informed the problem definition, not copied implementation. See [LICENSE](LICENSE) and [release notes](CHANGELOG.md).

The current source HTML report also lists repeated-content review groups
above the file list. Expand each group to see the exact unmatched old and
new paths sharing a digest. They remain added/removed, not guessed moves.
The group panel is independent of the file-list search and filters, including
in compact reports. This does not prove a rename or file provenance.


## Physical-file scale replay

The earlier compact-report comparison used synthetic manifests. This
[separate actual-file replay](examples/folder_scale_replay.py) creates
20,000 real fictional files across 200 directories (40,960,000 bytes),
scans them, and modifies one same-size file, moves one unchanged file,
removes one and adds one. Run from a source checkout:

```sh
python -B examples/folder_scale_replay.py --out local-scale-replay
```

On CPython 3.12.16 in one Linux cloud filesystem, three local runs
reported 19,997 unchanged and one of each other status; the full and
compact JSON rows were identical, both verification commands exited
1, and an independent byte oracle confirmed every before and after
path, size and SHA-256 in the second and third replays. Four compact report rows
occupied 16,304 bytes compared with 20,001 rows and 17,393,689 bytes
in full HTML. The underlying folder must still be read in full.

Observed wall time for the second replay was 2.566 seconds for scan,
2.933 for compact verify and 3.270 for full verify. The first run's
times were 2.671, 3.280 and 3.144 seconds respectively. The third
run from outside the checkout reported 3.414, 4.013 and 3.499. These are
measurements on one controlled local environment, not cold-cache
benchmarks, a speedup guarantee, network-drive performance, or browser
rendering measurements. The replay creates a new local folder and
leaves the fictional files and generated reports for inspection.


### Review source-archive membership before a future release

The development build reads [RELEASE-FILES.txt](RELEASE-FILES.txt)
rather than recursively including local working files. Update and
review the explicit list when adding intended release assets. It is
included in the source ZIP, so a clean extracted source bundle can
be built again without Git. The ZIP and zipapp contain only listed
inputs (plus generated entrypoint or packaged zipapp). This is a
file-membership contract, not a check that the contents of listed files
are safe to publish. For wheels, use the separate staged builder below rather than trusting
a working checkout.

On the preceding source revision, a benign synthetic untracked file
under `packreceipt/` was included in the zipapp and source ZIP, and
a benign ignored demo output was included in the source ZIP. No
such control artifact was published. The new build regression
deliberately adds both to one of two isolated copies and verifies
byte-identical output and exact manifest membership. It also rebuilds
both packages directly from the generated source ZIP without a Git
checkout, and a separate Git-checkout test compares the manifest with
all tracked files in the designated release scope. The published
v0.1.0 artifacts remain unchanged.

### Staged wheel creation

An independent local comparison showed that ordinary setuptools
`pip wheel .` can include a benign untracked Python module placed in
the package folder. This is expected package discovery behavior, not
a new setuptools defect. The development zipapp already uses the
explicit list, but direct wheel construction needs a separate staging
boundary. With Python, setuptools >=77 and wheel installed:

```sh
mkdir wheel-out
python scripts/build_wheel.py --out-dir wheel-out
```

The wrapper copies the exact release list to a disposable directory,
builds with local build dependencies and no package-index access, then
verifies exact package member names and bytes before exclusively
creating one wheel in the requested existing directory. Generated
dist-info metadata is a separate part of the wheel. The staged builder also checks exact supported SHA-2 RECORD coverage and sizes; [native pip control](examples/WHEEL-RESOURCE-REVIEW.md) explains why install exit zero is not sufficient. The actual
regression inserts a synthetic untracked module and requires it to
be absent; this does not certify listed source content or build tools.
The existing v0.1.0 release is unchanged.

#### Repeat a staged wheel build with a declared timestamp

Specify a UTC Unix epoch explicitly when byte-identical wheel builds
are needed on the same toolchain:

```sh
mkdir wheel-a wheel-b
python scripts/build_wheel.py --out-dir wheel-a --source-date-epoch 1700000001
python scripts/build_wheel.py --out-dir wheel-b --source-date-epoch 1700000001
```

The option overrides ambient `SOURCE_DATE_EPOCH` only for the child
build process. It accepts dates from 1980-01-01 to 2107-12-31 UTC.
ZIP stores two-second precision, so the odd second here is represented
as 2023-11-14 22:13:20. The wrapper checks the actual timestamp of every
member before writing the wheel. Without the option, the previous
ambient/default behavior is retained.

A real baseline experiment at source commit
[7226e41](https://github.com/aevumworks/packreceipt/tree/7226e417aeded7c8e7ef3647b37d1599b8709d8d)
used CPython 3.12.16, pip 26.3, setuptools 84.2.1 and wheel 0.48.0.
Two ordinary builds had the same 30,794-byte length and identical
unpacked member names and payloads, but different ZIP timestamps and
SHA-256. Two builds with environment epoch 1700000000 instead had
identical bytes (SHA-256
`ed2f6a65a97b83484270c3c0e46741c2f7dffe236022bf0ed18536416e9b0b84`).
The new regression uses the explicit CLI option in two source copies
with different file mtimes and ambient epochs; it compares complete
wheel bytes, checks every ZIP timestamp, then installs one wheel into
a disposable target and runs its demo. This is same-toolchain evidence,
not a claim of cross-platform or cross-version byte reproducibility.
The old published release assets remain unchanged.

#### Review a complete local release set before distribution

A wheel, standalone zipapp and source bundle may each be internally
valid but come from different builds with the **same version string**.
Run the source-only receipt from the independently approved, trusted
PackReceipt checkout:

```sh
python scripts/release_set_review.py --zipapp dist/packreceipt-0.1.1.dev0.pyz --bundle dist/packreceipt-0.1.1.dev0.zip --wheel wheel-out/packreceipt-0.1.1.dev0-py3-none-any.whl
```

Use the actual build filenames. This checks the exact declared package
bytes in the standalone zipapp and wheel, all declared source files
in the bundle, its embedded zipapp against the supplied standalone
archive, and the wheel's internal RECORD separately. The wheel's
generated version-specific dist-info files are excluded from source
byte comparison but remain covered by RECORD. It checks fixed bounded
archive bytes without extracting or executing those artifacts.
Exit 0 means all eight checks match (including the four declaration gates below); exit 1 identifies differences;
exit 2 means review unavailable. Reports include artifact hashes and
changed path names. The approved source checkout is the reference,
not a manifest reconstructed from the delivered archives.

Actual local regression: built two ordinary complete release sets
from independent copies at the same version, changing only a
fictional comment in one package module. Both wheels had valid RECORD.
The following are real receipt outcomes:

| Supplied set vs approved source | Standalone | Bundle | Wheel package | Wheel RECORD | Exit |
| --- | --- | --- | --- | --- | ---: |
| Approved set | match | match | match | match | 0 |
| Mixed, changed wheel | match | match | different | match | 1 |
| Mixed, changed standalone | different | different | match | match | 1 |
| Entire changed set | different | different | different | match | 1 |

This does not authenticate the sender, resolve dependency compatibility,
prove the generated metadata's semantics, or replace an installed
runtime smoke test. Use trusted settled inputs; the archive byte
limit is 128 MiB per artifact, ordinary members 32 MiB each, no more
than 10,000 members. No published artifacts were changed.
Run the genuine build/review reproduction with
`python -m unittest discover -s tests -p test_release_set_review.py -v`
using locally installed supported wheel build dependencies.

- [Approved plan, output identity and transfer handoff](examples/CONTRACT-PIN-HANDOFF.md): actual two-program replay demonstrates why a valid receipt can preserve the wrong package.

For a combined document-delivery example, see [PDF attachment acceptance and ZIP transport](examples/PDF-ATTACHMENT-HANDOFF.md): a semantically altered PDF may pass a receipt of the already-altered sender folder, while a correct PDF may arrive without its guide.

[Workbook declaration acceptance and ZIP transport](examples/XLSX-DECLARATION-HANDOFF.md) also distinguishes a reviewed package-only rewrite from an unapproved byte substitution, even when the underlying workbook members and data agree.

#### Review whether a recommended wheel launcher is declared

[Native wheel plugin roster](examples/WHEEL-PLUGIN-REVIEW.md): two valid wheels with disjoint installed files can declare the same plugin group/name; actual first-match discovery changes with search order. `wheel-plugin-review` independently checks exact approved wheel, group and target declarations without installing or importing code.

[Actual OpenAI SDK wheel calibration](examples/WHEEL-COMMAND-REVIEW.md): four public wheels have valid RECORD yet the two 3.x wheels omit the recommended command launcher. The portable `wheel-command-review` checks an independently pinned wheel for explicit console or source-module declarations, not runtime subcommands.

#### Verify the intended installed console-script target

An archive can contain the expected package bytes and a valid RECORD
yet install an unintended command. The separate
[console-script receipt](scripts/wheel_entrypoint_review.py) first
checks the wheel's complete supported SHA-2 RECORD, then compares exact
`console_scripts` names and targets against independently approved JSON.

```sh
# Example approved contract for the fictional test package:
printf '%s\n' '{"receipt-fixture":"entryreceiptfixture:approved"}' > approved.json
python scripts/wheel_entrypoint_review.py received.whl approved.json
python -B -m examples.wheel_entrypoint_replay
```

Actual local pip 26.3, setuptools 84.2.1 and wheel 0.48.0 built two
fictional wheels without external dependencies or index access.
Both contain the exact same Python package source with two harmless
functions, both have valid RECORD, and both install and invoke the
generated executable with exit 0. Only the approved target prints
`APPROVED`; the other prints `OTHER`. The
[frozen native receipt](examples/wheel-entrypoint-observed.json)
rejects the second target, though its metadata and RECORD are
internally consistent. No third-party package executes in this replay.

Exit 0 means valid RECORD and exact approved console-script bindings;
1 means a mismatch; 2 means unavailable/unsupported evidence.
The read-only checker never installs or executes the reviewed wheel.
It accepts trusted bounded wheel files, one unsigned RECORD,
unambiguous metadata, and simple `module:callable` declarations;
it refuses default inheritance, duplicate or case-colliding command
names and extras syntax. Other entry-point groups, wheel scripts,
dependency metadata, actual callable behavior and complete installation
safety are intentionally outside this receipt. A separate native smoke
test remains necessary for runtime behavior. This is expected build
configuration semantics, not a pip defect.

The actual PackReceipt staged build and release-set acceptance now
consume the checked-in, independently reviewed
[`release_console_contract.json`](scripts/release_console_contract.json).
The release-set comparison adds a fifth gate, `wheel_console_scripts`,
alongside source/zipapp membership, package bytes and RECORD.
A native regression builds the actual PackReceipt package from a
disposable copy with only `project.scripts` changed to another callable.
The wheel passes all four former checks, but the fifth detects
`target_changed`; the staged builder also returns 2 and emits
**zero** wheels. The alternate entry point is not invoked.
Changing an intended public command requires an explicit review of
the contract and ordinary runtime smoke tests, not simply updating it
from a received wheel. No release is created by these tests.


The [wheel compatibility declaration review](examples/WHEEL-TAG-REVIEW.md)
checks filename versus internal WHEEL tag sets and an optional universal
purelib policy. An actual pip install passed a fictional wheel despite
its inconsistent internal compatibility tag and valid RECORD. The staged
builder and release-set checker now require `py3-none-any` in both tag
sets plus `Root-Is-Purelib: true` for PackReceipt. Two real same-source
wheel rewrites with recalculated RECORD pass the five prior release-set
checks but fail `wheel_compatibility`. A staged build with changed tag
metadata is rejected before writing a wheel. This is a declaration gate,
not proof of actual cross-platform runtime behavior.

The release builder and release-set checker also compare exact declared
`Requires-Python`, `Requires-Dist` and `Provides-Extra` against the independent
[saved dependency contract](scripts/release_dependency_contract.json).
Three deliberately altered copies of the actual development wheel retained
identical package bytes, command entry points, compatibility tags and a
recomputed valid RECORD. The former six checks accepted all three.
Actual offline pip installation under Python 3.12 rejected the changed
Python floor and missing dependency, but accepted the unexpected extra.
The seventh gate rejects all three; a real staged build with an added
dependency emits no wheel. The contract must be reviewed independently
when changing the project's supported Python or dependency declarations.
This checks exact selected metadata, not the solvability of a dependency graph.

The eighth gate checks PackReceipt release identity: the exact wheel
filename, unique expected dist-info roster and single Name/Version
metadata fields against the approved source version. Four altered
real development wheels passed the previous seven checks, including
RECORD and dependency declarations. Offline pip rejected a wrong Name,
but installed a wrong metadata Version, a renamed wheel, and duplicate
Name headers. In the wrong Version case, installed distribution metadata
reported 9.9.9 while the actual imported module reported 0.1.1.dev0.
The exact identity gate rejects all four before distribution; it is not a
general PEP 440 normalization or third-party wheel identity checker.

The [same receipt's public-wheel calibration](examples/WHEEL-TAG-REVIEW.md#independent-public-artifact-calibration) verifies five checksum-pinned PyPI artifacts spanning pure Python, Linux ARM64, abi3, and macOS ARM64. Real directory entries are handled separately from file hashes. No wheel is installed or executed during review.

[Exact ordered indexed-position receipt](examples/GLTF-TRIANGLE-REVIEW.md) (source, portable app, or installed CLI: `packreceipt gltf-triangle-review approved.glb received.glb`): actual Three.js decodes four GLBs with identical BIN bytes, counts and bounds. A wrong vertex reindex or reversed winding changes the submitted position sequence; a consistent reindex matches. A second three-layout native replay verifies packed/strided equality and catches wrong interleaved offsets despite unchanged counts and bounds. No renderer or appearance guarantee.

For default shape-key/morph delivery, opt in to
`packreceipt gltf-triangle-review approved.glb received.glb --default-morph-pose`.
[Seven native GLTFLoader checks](examples/GLTF-TRIANGLE-REVIEW.md#default-morph-pose-is-a-separate-acceptance-boundary)
show that identical base positions, BIN bytes and posed bounds can still hide the wrong
default mesh or node weights; a consistent target reorder matches. Scoped to a single
identity mesh node and exact float32 default local positions.

#### Check the wheel's literal dependency declarations before installation

`packreceipt wheel-review received.whl --dependency-contract approved.json`
also compares independently approved Requires-Python, Requires-Dist and
Provides-Extra declarations from the same RECORD-verified archive.
Actual offline pip dry-run resolution of seven synthetic wheels shows
consistent RECORD/tags and successful resolver exit can still omit a
dependency or select the wrong version. This opt-in local checker does
not resolve dependencies or execute code. [Recipe and runnable evidence](examples/WHEEL-DEPENDENCY-REVIEW.md).

#### Verify exact wheel identities in an admitted pip plan

`packreceipt pip-plan-review approved.json pip-report.json` detects a
different archive with the same distribution name and version, as well
as missing/extra entries and changed versions, in a supported local pip
dry-run report. Four real offline resolver plans all succeed; only one
matches the independently approved roster. [Runnable example and scope](examples/PIP-PLAN-REVIEW.md).

For mutable local-directory pylock entries, [independent local source review](examples/LOCAL-LOCK-SOURCE-REVIEW.md) checks exact approved file membership and bytes before a build. Actual offline pip installs produced different module bytes while the path lock stayed byte-identical. Try the three CLI outcomes without installing anything: `python -S -B -m examples.try_local_lock` (Python 3.11+).

[Co-installed wheel library destinations](examples/WHEEL-SPREAD-REVIEW.md):
`packreceipt wheel-review received.whl --require-coinstalled-libs` checks
exact file destinations before installation. Five internally consistent
fictional wheels all install with real offline pip exit 0, but four merge
two input paths into one when purelib and platlib share the library
directory. This opt-in check rejects destination and file-ancestor
conflicts; it does not install or execute any candidate.

For an explicit selected wheel set, `packreceipt wheel-set-review first.whl second.whl`
rejects shared library destinations even if every individual wheel passes.
In five native offline pip co-installations, four pairs claim the same
file in two installed RECORDs; three pairs have a mismatched installed
hash, and identical-byte ownership also fails. [Details and replay](examples/WHEEL-SPREAD-REVIEW.md#cross-distribution-ownership-is-a-separate-check).

An independent calibration on two public, checksum-pinned OpenCV 5.1.0.95
Windows ARM64 wheels found 41 shared destinations, three with different
actual bytes (including the binary module), despite individually passing
RECORD and library-path checks. `--max-member-mib 64` is an explicit
option for larger members, with the 128 MiB combined limit unchanged.
[Public artifact replay](examples/WHEEL-SPREAD-REVIEW.md#real-public-wheel-calibration-opencv-on-windows-arm64).

The selected wheel projection also integrates into the existing
`pip-plan-review ... --require-contract-sha256 HEX --wheelhouse downloaded --require-coinstalled-libs`
gate. With the real pinned OpenCV pair, native pip dry-run and exact
download delivery both pass while 41 library collisions fail the
combined gate. An approved raw hash is rechecked on the same snapshot
used for projection. [Native workflow](examples/WHEEL-SPREAD-REVIEW.md#combine-exact-pip-planning-artifact-delivery-and-shared-path-checks).

### Generated Windows launcher destinations

A wheel declaring both `demo` and `demo.py` can have distinct names and valid
RECORD/tags, yet pip 26.3's vendored distlib generates `demo.exe` for both.
The actual generator was exercised against seven benign declarations using
its Windows launcher generation branch on Linux (native Windows CI also
runs the calibration). Two generated files in one temporary directory
occupied the same path and the second payload replaced the first. No
launcher was executed.

```sh
python -S -B -m packreceipt wheel-review received.whl --require-windows-launcher-unique
```

The opt-in checks the declared console/GUI launcher destinations with ASCII
casefold for pip 26.3's default single variant. It distinguishes `demo.py`
and `demo.PY` according to the actual suffix logic, and rejects unsupported
raw scripts and special pip/setuptools versioned entry points rather than
claiming full Windows installation compatibility. It does not install
the wheel, execute code, infer an arbitrary installer's behavior, or validate
the entire Windows filesystem namespace. Exit 1 indicates a destination
collision or other recognized wheel mismatch; exit 2 means unsupported evidence.

### Declared POSIX script destinations on case-insensitive filesystems

The opt-in `--require-posix-script-case-unique` checks the combined declared
script namespace: ordinary console/GUI entry-point names and direct
`.data/scripts/` destinations. It reports collisions under ASCII casefold
(including exact duplicate declarations). Ordinary RECORD and tag checks
do not cover this namespace. For example:

```sh
python -S -B -m packreceipt wheel-review received.whl --require-posix-script-case-unique
```

An actual package reported in [pip #14550](https://github.com/pypa/pip/issues/14550)
has a generated console script `tsvz` and a raw `TSVZ` script. Three
checksum-pinned public wheels were independently downloaded and read,
without installing or running them. TSVZ 5.27 and 5.33 universal wheels
have matching ordinary RECORD/tags but both declare this collision; the
5.33 macOS-specific wheel has only the generated script and passes.
See [exact versioned wheel observations](examples/wheel-script-case-observed.json).
To reproduce, download those three wheels by filename from their official
[5.27 files](https://pypi.org/project/TSVZ/5.27/#files) and
[5.33 files](https://pypi.org/project/TSVZ/5.33/#files), and run
`python -S -B -m examples.wheel_script_case_replay DIRECTORY`.
The replay checks each exact PyPI SHA-256 and leaves all bytes unchanged.

This is a conservative **declared** case-insensitive POSIX namespace policy,
not a reproduction of macOS APFS uninstall, proof of actual pip wrapper
generation, or a Windows .exe launcher collision check. Installers may omit
some declared scripts. Unicode filenames, nested script paths and unsupported
entry-point syntax are refused; ordinary wheel review remains unchanged
unless explicitly requested.

[Multi-run pip plan matrix](examples/PIP-PLAN-REVIEW.md#qualify-a-declared-matrix-of-resolver-invocations):
the same unpinned requirement roster can select two compatible exact
wheel sets simply by changing request order. The opt-in matrix command
preserves each approved case's missing, different or exact result.

### Check the selected source-module binding after installation

[Import-origin review](examples/IMPORT-ORIGIN-REVIEW.md): a valid pip
installation may be shadowed by the project folder, even when the shadow
has identical bytes and runtime output. The development CLI checks a
pinned top-level source binding against explicitly ordered roots without
importing the module. Four native installation/runtime controls. Compile an
approved import contract directly from a pinned wheel with
`wheel-import-contract`; two real public wheel calibrations check the
installed origin and identical-byte shadow without importing either library. Try
without pip or installing anything:
`python -S -B -m examples.try_import_origin` (nine CLI verdicts).

[Installed Node module origin review](examples/NODE-IMPORT-REVIEW.md):
`packreceipt node-import-review` checks the approved caller,
import/require condition, selected root-relative path and hash without
executing package modules. Eight synthetic cases plus the actual
Agents SDK/MCP binding expose missing dependencies masked by ancestors.

### Verify ONNX input and output interface separately from weights

[ONNX interface review](examples/ONNX-INTERFACE-REVIEW.md) qualifies
nine actual CPU-runtime synthetic graphs with identical initializer
bytes. Input names, ordered outputs, dtype, fixed and symbolic
dimensions, and overridable initializer declarations can change
without changing a weight. The metadata-only receipt verifies the
approved tensor interface, with optional consistent symbolic rename,
and never runs an untrusted delivered model or loads external weights.

**Quantized weights ≠ quantized cache:** [actual pinned ONNX cache budget
comparison](examples/ONNX-CACHE-BUDGET.md) checks four public graph
headers without external weights. The two Llama-3.2-1B variants at
batch 1 / past 4096 declare 128 MiB (FP16) versus 256 MiB (Q4) logical
past-input cache tensors because their declared cache dtypes differ.
This is a metadata-only preflight, not measured VRAM.

### Observe ONNX Runtime kernel input precision

A successful FP16 CPU graph run can still invoke FP32 kernels. Two small
native controls passed the same numerical and output dtype checks on ORT
1.18.1 and 1.23.2, but profiling found 6 and 4 additional casts respectively
in the older runtime's FP16 graphs. [Kernel dtype receipt and calibration](examples/ONNX-KERNEL-DTYPE-REVIEW.md)
checks selected observed kernel inputs, provider and count, not full-model compatibility.

### Check exact chat token delivery across tokenizer revisions

Two pinned public Qwen tokenizers have identical base vocabulary mappings
and ordered merges, yet substituting only the older template on the same
Qwen3 tokenizer changes 13 of 16 controlled chat cases. The
[chat token receipt](examples/CHAT-TOKEN-REVIEW.md) verifies rendered text
and exact token-ID digests against independently approved fixtures, offline.

### Check named ONNX recurrent state routing

Even identical shape, dtype and logical byte counts can conceal incorrectly
connected recurrent state. Six actual CPU synthetic two-step runs all
deliver 48 logical bytes, but positional order, layer swaps, K/V swaps or
duplicated source state change the values. The [route receipt](examples/ONNX-CACHE-ROUTE.md)
uses independently approved exact names and a pinned graph file.

### Inspect GGUF quantization and tensor ranges

Two pinned public Qwen GGUF headers show Q4_K_M contains Q4_K, Q6_K and
F32 tensors (~5.0031 actual declared payload bits/element), while Q8_0
has ~8.5019. The [bounded GGUF header review](examples/GGUF-HEADER-REVIEW.md)
(`python -S -m packreceipt gguf-header-review model.gguf` in development) checks tensor extents without loading weights; both complete inventories
match native gguf 0.17.1, and invented overlap/unaligned layouts are refused.

### GGUF numbered shard delivery

Check the complete adjacent numbered family and optional independently approved per-file SHA-256, not just each header. See [GGUF shard review](examples/GGUF-SHARD-REVIEW.md).

### Use a single composite action to verify a CI delivery (development source)

The repository root includes a composite action that wraps the existing
read-only `verify` CLI. Use a reviewed full commit SHA, with Python 3.10+
already available on the runner and an independently approved manifest:

```yaml
- uses: aevumworks/packreceipt@REVIEWED_FULL_COMMIT_SHA
  id: verify
  with:
    manifest: approval/manifest.json
    manifest-sha256: INDEPENDENTLY_APPROVED_SHA256
    folder: received/payload
    html: reports/verify.html
    json: reports/verify.json
```

Paths are relative to the caller workspace; reports must be new files in
existing directories outside the candidate. Neither files nor manifest
are overwritten. There is no implicit approval generation, install,
network transfer or shell interpolation of input path values.
Exit 0 matches; exit 1 differs; exit 2 is unavailable. The action emits
`verdict` and `exit-code` and fails nonzero, so do not turn off failure
handling in an actual release gate. A diagnostic job may explicitly use
`continue-on-error` to inspect a known negative control.
See [GitHub composite action documentation](https://docs.github.com/en/actions/tutorials/create-actions/create-a-composite-action)
for pinned uses and output syntax. Development checkout only; no Marketplace
listing or published release tag. Verify trusted quiet local files.

### Model delivery: the generation stop-token set is independent

[Generation-stop declaration review](examples/GENERATION-STOP-REVIEW.md):
two actual pinned Qwen releases have a scalar EOS in model/tokenizer
configuration but two EOS IDs in the explicit generation configuration.
Using the actual Transformers model-config fallback loses the second
identifier. Four of ten invented stop-index traces then differ.
The standalone no-model CLI compares a delivered declaration against
an independently approved SHA-256 and reports missing/unexpected IDs.

[Padded token and attention mask receipt](examples/PADDED-TOKEN-REVIEW.md): native Qwen3 tokenizer produces identical active sequences under left/right padding; pairing the wrong mask changes two active rows despite identical ID arrays and counts. Dependency-free `padded-token-review` checks exact row order, masks and selected token hashes; no model inference.

Native Qwen3 special-token control: reconstructing mask from ID equality drops legitimate active instances of the pad token. [Evidence and CLI parity](examples/PADDED-TOKEN-REVIEW.md#token-id-equality-is-not-an-attention-mask-rule).

Create a hash-only receipt from explicit local batch arrays using `packreceipt padded-token-capture`; compare independently pinned receipts with `padded-token-review`. [Two-command capture example](examples/PADDED-TOKEN-REVIEW.md#capture-and-review-your-own-explicit-arrays-from-the-command-line).

[OCI image platform metadata review](examples/OCI-PLATFORM-REVIEW.md): compare
an independently pinned index's advertised platforms against verified
manifest/config bytes. Eight real Alpine platforms matched, eight attestation
records excluded; synthetic internally hash-consistent mismatches were
rejected. No image layers or execution.

The [OCI layer receipt](examples/OCI-PLATFORM-REVIEW.md#verify-a-selected-manifests-actual-layer-transport-and-uncompressed-identity)
checks compressed layer digests and the ordered uncompressed DiffIDs separately.
One real Alpine amd64 layer (3,794,375 bytes) expands to 8,587,264 verified bytes;
no TAR extraction, layer execution, or full image validity claim.

[Selected OCI path acceptance](examples/OCI-PLATFORM-REVIEW.md#verify-one-ordinary-final-path-across-ordered-layer-removals)
distinguishes removed, replaced and retained file evidence even when every
layer transport digest and DiffID is correct; no extraction or image execution.

[OCI layout copy scope acceptance](examples/OCI-PLATFORM-REVIEW.md#a-successful-digest-preserving-copy-can-still-omit-platforms)
distinguishes a correct single-platform copy from incomplete all-platform delivery.

[Native npm bin-link acceptance](examples/NPM-BIN-REVIEW.md): actual local npm installs can select a transitive executable even when the direct package and its contents are present. On POSIX, check the approved link, declared target and SHA before running a CLI.

## Go module entry lookup

[Real Go SDK source verification](examples/GO-MODULE-ENTRY-REPLAY.md):
16/16 examples discovered from their own module, 0/16 from the root
command's module. Package lookup only; no example execution.

[Opt-in cubic translation retiming receipt](examples/GLTF-CUBIC-TRANSLATION-REVIEW.md) checks corresponding Bézier controls for a minimal animated GLB; two pinned native Three.js versions show changes despite identical key poses and duration.

### Printable-path report generation

The current renderer takes a fast path when every character in a path
is printable. No escaped control, line/paragraph separator or listed
bidi-format character can qualify; all other paths retain the original
scalar formatting. The test checks that implication over the runtime's
Unicode code points and compares full and compact HTML byte-for-byte
in both languages, including paths with control characters.

```sh
python -S -B -m examples.report_path_benchmark
```

This optional local benchmark creates invented receipt manifests with
one changed file, without reading an actual folder. Direct previous
and current source renders on Python 3.12.16 were byte-identical.
For 100,000 files, compact HTML rendering took 1.575→0.134 seconds;
for 30,000 files, full HTML rendering took 2.651→0.544 seconds in
one observed run. The timings cover report generation only, not
folder scans, browser rendering or general platform performance.

### Literal filename delivery review (development)

`python -m packreceipt literal-name-review original delivered --rule 'prefix=a=b'`
checks flat regular-file folders against explicit literal prefix/suffix rules
and SHA-256 payloads, without modifying files. See
[the native acceptance study](examples/LITERAL-NAME-DELIVERY.md).
