# PackReceipt

[Versioned zipapp name receipt](examples/ZIPAPP-NAME-RECEIPT.md): distinct source versions can collapse into one default archive name.

Check what changed in a delivery folder, then verify what arrived.

PackReceipt reads ordinary folders and creates SHA-256 manifests. Compare two versions or check a received folder against the sender's receipt. The result is a self-contained HTML report with path search, status filters, expandable hashes and a print view. Nothing is uploaded; source files are read, never rewritten.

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

## Six delivery checks in one local trial (no installation)

Requires Python 3.10+. [Download the pinned, tested source ZIP](https://github.com/aevumworks/packreceipt/archive/369622d8e7e48cf8b57bb6914da1acf786f7a1de.zip), extract it and open a terminal in the extracted project root. Run:

```sh
python -S -B -m examples.try_receipts
```

For the current development CLI, `python -S -B -m packreceipt --help` groups all commands by task, starting with folder deliveries. Command-specific help is unchanged in option coverage.
[Prepare an independently verified local candidate](examples/CANDIDATE-PREPARATION.md): two builds, eight artifact checks and actual offline installation, without publishing.

[Documentation path delivery review](examples/MARKDOWN-DELIVERY-REVIEW.md): verify local links in an explicit documentation roster without extracting or fetching anything.

[Numeric-release comparison gate](examples/TORCH-VERSION-GATE.md): independently check conflicting runtime version decisions before trusting a compatibility result.

Look for `"trial_ok": true`, `"all_receipts_exercised": true` and `"verdict_count": 17`.
Six receipt groups use invented files only, with no network or third-party dependencies.
SQLite 3.37+ is required for the foreign-key group; older bundled SQLite versions explicitly
report that group in `skipped` and execute the other 14 verdicts. Intentional mismatches
exit 1 inside the trial; the trial itself exits 0 when all executed outcomes agree.

| You need to know | Command | Trial catches |
| --- | --- | --- |
| Did the delivered folder change? | `scan` / `verify` | same-size changed file, missing file |
| Does a wheel match compatibility, RECORD and independently approved dependencies? | `wheel-review` / `wheel-dependency-contract` | RECORD passes but platform tag differs or required dependency disappears |
| Are both model shard and runtime-owner inputs independently approved? | `model-input-review` | [One up-front model input check](examples/MODEL-INPUT-REVIEW.md) |
| Will a Compose migration select the same persistent storage? | `compose-storage-review` | [Resolved storage declaration receipt](examples/COMPOSE-STORAGE-REVIEW.md) |
| Do local Safetensors weights match the approved shard index? | `safetensors-index-review` | [Header-only shard ownership receipt](examples/SAFETENSORS-INDEX-REVIEW.md) |
| Does a saved uv environment contain undeclared installed module owners? | `python -m packreceipt uv-runtime-review` | [Runtime ownership receipt](examples/UV-RUNTIME-OWNERSHIP.md) |
| Could a pinned npm lockfile contain root bin-name collisions? | `npm-bin-lock-review` | potential collision before installation |
| Does an installed npm bin link select the approved direct dependency? | `npm-bin-review` | successful install, wrong executable |
| Does an npm package select the approved export file? | `npm-export-review` | existing but wrong module target |
| Does a settled SQLite file retain approved foreign keys and valid references? | `sqlite-fk-review` | integrity OK but orphan or missing constraint |
| Did a repacked GLB preserve ordered local triangle positions? | `gltf-triangle-review` | same bounds but reversed winding |
| Did a default morph pose survive? | `gltf-triangle-review --default-morph-pose` | same BIN, wrong node weight; baked equivalent passes |

[Cross-platform source CI](https://github.com/aevumworks/packreceipt/actions/runs/52175293849). I independently downloaded this exact archive (SHA-256 `37801be3fd4544b0a0b8021c8ef64e2bb3599bbdda86de000a22d2eb2a500672`) and executed all 17 verdicts using Python 3.12.16. This is a development snapshot, not a new release.

The trial is a source-only introduction; it creates and deletes its own temporary fixtures and does not install or execute package contents. These specific receipt commands are included in *current development* source and locally built zipapps/wheels, not the published v0.1.0. See the individual guides for exact scopes and real native calibration.


[Research delivery gate](examples/RESEARCH-DELIVERY-GATE.md): one source ZIP, one offline command checks notebook evidence, distinct resampling blocks, and independently approved delivery.

## Check your own delivery

Requires Python 3.10+ in the trusted extracted development source. Create the receipt outside the folder you are checking.

```sh
python -S -B -m packreceipt scan ./delivery --out ./delivery-receipt.json
python -S -B -m packreceipt verify ./delivery-receipt.json ./received --html ./received.html
```

Open the generated HTML locally. Exit 0 means agreement, 1 means differences, 2 means unavailable evidence or an error. Use `--lang zh` for Chinese reports. This is a byte-and-path receipt, not proof of safety or runtime correctness.

![Real report from the original synthetic exhibition-design demo](docs/preview.png)

## Choose a workflow

| Task | Tested guide |
| --- | --- |
| Folder delivery or revision | [Complete workflow](REFERENCE.md#use-the-tested-development-source) |
| Python installation | [Wheel target](examples/WHEEL-TARGET-REVIEW.md), [pip target](examples/PIP-PLAN-REVIEW.md) |
| JavaScript package | [npm export binding](examples/NPM-EXPORT-REVIEW.md) |
| 3D asset | [Ordered triangles](examples/GLTF-TRIANGLE-REVIEW.md), [GLB delivery kit](examples/GLB-ORIGIN-REVIEW.md#replay-the-actual-files-without-blender) |
| Database artifact | [SQLite foreign keys](examples/SQLITE-FK-REVIEW.md) |
| Model packaging | [GGUF](examples/GGUF-HEADER-REVIEW.md), [prompt token contract](examples/PROMPT-CONTRACT-REPLAY.md) |
| CI artifact handoff | [Artifact digest versus declared delivery](REFERENCE.md#why-use-a-receipt-if-ci-already-checks-artifact-digests) |

**[Full research reference, examples and limitations](REFERENCE.md)** · [中文完整参考](REFERENCE.zh-CN.md) · [Validation](docs/VALIDATION.md) · [License](LICENSE)

This is the development source. The old published v0.1.0 does not include all newer commands. See the full reference for exact version, scope, and native replay evidence.

## Windows executable version declarations

[Read-only version resource review](examples/PE-VERSION-RESOURCE-REVIEW.md) distinguishes absence from declared version strings and fixed tuples on trusted, pinned PE files without executing them. Optional pefile dependency.

- [Inline script lock intent](examples/SCRIPT-METADATA-LOCK-REVIEW.md): verify PEP 723 Python constraints and exact direct pins before trusting a generated lock; 96 offline native controls.
- [Poetry optional-extra roster](examples/POETRY-EXTRA-ROSTER.md): detect normalized extra aliases and missing direct lock members before installation.

- [Local Git object-format lock review](examples/GIT-OBJECT-LOCK-REVIEW.md): distinguish SHA-1/SHA-256 source identity from a dependency manager's lock success.

[Recursive MANIFEST roster review](examples/RECURSIVE-MANIFEST-ROSTER.md): independently verify membership before reducing repeated glob traversal. Native Setuptools proof includes actual local file trees and duplicate counts.

[Git export contract replay](examples/GIT-EXPORT-CONTRACT.md) distinguishes the raw tree from explicitly transformed source archive payloads.

[Explicit Git export plan verifier](examples/GIT-EXPORT-PLAN-REVIEW.md) checks deliberate copy, omit and exact full-commit substitution actions against a pinned tree.

[Staged explicit Git source archive](examples/GIT-EXPORT-STAGE.md) produces a deterministic new ZIP from a pinned transformed export contract.

[Safetensors logical payload receipt](examples/SAFETENSORS-LAYOUT-RECEIPT.md) tests NumPy layout round trips beyond tensor header equality.
