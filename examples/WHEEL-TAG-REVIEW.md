# A successful wheel install does not establish matching compatibility declarations

The [wheel binary distribution specification](https://packaging.python.org/en/latest/specifications/binary-distribution-format/)
defines compatibility tags in the filename and Tag headers inside WHEEL.
The two sets can disagree even when RECORD correctly describes every
member. The optional PackReceipt receipt expands dot-compressed tags,
checks the exact filename/internal tag set agreement, and retains the
Root-Is-Purelib declaration.

```sh
python -m scripts.wheel_tag_review project-1.0-py3-none-any.whl
python -m scripts.wheel_tag_review project-1.0-py3-none-any.whl --require-universal
```

The second command explicitly requires only py3-none-any in both sets
and Root-Is-Purelib true. It is a narrow release policy, not a general
rule that every wheel must be pure or universal. Exit 0 means the
declared requirements match, 1 mismatch, 2 unavailable/unsupported.
The checker uses the existing bounded unsigned-wheel RECORD check.
It checks tag declarations only, not whether Python or native code
actually supports a platform, Python requirement metadata, or package
trustworthiness. No installation or code execution occurs during review.

## Actual build and install control

```sh
python -m pip install setuptools==84.2.1 wheel==0.48.0
python -m examples.wheel_tag_replay
python -m unittest discover -s tests -p test_wheel_tag_review.py -v
```

A disposable fictional Python package is built with setuptools/wheel.
Each candidate keeps identical module bytes and a valid recalculated
RECORD. In local CPython 3.12.16 with pip 26.3:

| Variant | Filename tag | WHEEL tag | Purelib flag | pip install | Explicit universal receipt |
| --- | --- | --- | --- | --- | --- |
| Approved | py3-none-any | py3-none-any | true | 0 | match |
| Wrong internal | py3-none-any | cp39-cp39-win_amd64 | true | 0 | different |
| Nonpure flag | py3-none-any | py3-none-any | false | 0 | different |
| Wrong filename | cp39-cp39-win_amd64 | py3-none-any | true | 1 | different |

In all three successful installs, the installed package function printed APPROVED.
The replay calls that function in an isolated Python process, verifying its
module path belongs to the installed target, independently of platform-specific
console launcher placement.
The incompatible filename is rejected on this runtime; the incompatible
internal tag was not rejected by pip in the tested build. This is a
scoped observed behavior, not a claim that the installer is defective.
The explicit compatibility receipt independently rejects both
inconsistent tag sets, and the optional universal policy rejects the
nonpure declaration. No published release was modified or installed.

PackReceipt now applies the explicit universal policy in its staged wheel
builder and release-set review. The native regression changes the internal
tag or purelib flag on a disposable real PackReceipt wheel, repairs RECORD,
and verifies all five existing gates still pass while compatibility fails.
In a separate actual staged build the altered tag is rejected before output.

See [observed JSON](wheel-tag-observed.json) for the exact per-variant
receipts.

## Independent public artifact calibration

Five exact wheels were downloaded from PyPI and SHA-256 verified against
the official version-specific JSON index. Nothing was installed or
executed. The original receipt accepted the two pure Python wheels but
refused the three platform-specific wheels because their archives contain
ordinary empty directory entries, which are not file rows in RECORD.
Following the [wheel format specification](https://packaging.python.org/en/latest/specifications/binary-distribution-format/),
the revised receipt handles those directory entries separately from file
coverage, refuses path collisions or nonempty directories, and retains the
same file hash and size checks.

| Published wheel | File entries | Directory entries |
| --- | ---: | ---: |
| packaging 25.0, universal | 23 | 0 |
| six 1.17.0, compressed Python tags | 6 | 0 |
| Pillow 12.0.0, Linux ARM64 | 138 | 4 |
| cryptography 46.0.3, Linux x86-64 abi3 | 107 | 20 |
| NumPy 2.3.5, macOS ARM64 | 1026 | 96 |

All five now have exact file coverage and matching expanded compatibility
sets, independently cross-checked using packaging 26.4's filename and
tag parser. Only the packaging wheel satisfies the narrower exact
`py3-none-any` PackReceipt policy; the others are not defective.
The pinned [source URLs, hashes and observed receipts](public-wheel-observed.json)
allow independent offline verification. Download the listed URLs into an
empty directory without installing the wheels, then run:

```sh
python -m examples.public_wheel_replay /path/to/downloads
```

This is an artifact-level calibration, not a claim that the native code
runs here, nor an upstream PR or a full wheel security audit.

## Stronger RECORD hashes and file sizes

The general read-only receipt accepts canonical unpadded SHA-256,
SHA-384 and SHA-512 RECORD digests, including mixed algorithms.
Other algorithms are outside this deliberately narrow policy.
The actual wheel 0.48.0 `WheelFile` verifier read all members of nine
fictional-wheel variations. It agreed on the four correct strong-hash
variants, rejected changed bytes and SHA-1/MD5; an incorrect declared
size with otherwise correct SHA-384 hash was read successfully by
WheelFile but caught by the PackReceipt size check. The verifier also
read the SHA-224 variant that the stricter PackReceipt policy refused.
These are observed library read outcomes, not a claim about every
installer or a vulnerability report. No fictional package was executed.

```sh
python -m unittest discover -s tests -p test_wheel_record.py -v
```

## Optional Linux ELF machine header verification

```sh
python -S -B -m packreceipt wheel-review package.whl --require-elf64-machine x86_64
```

Choose `x86_64` or `aarch64` explicitly. This requires matching Linux
filename/internal tags, a passing RECORD, at least one ELF object, and
ELF64 little-endian machine headers matching the chosen architecture.
Non-ELF members with ordinary shared-object suffixes fail; malformed
ELF headers are unavailable evidence. It also scans ELF members without
a shared-object suffix. The check does not load libraries, assess ABI
versions, dynamic dependencies, instruction-set extensions, symbol
compatibility or trust. Not a macOS/Windows binary verifier.

An independent native pip dry-run with two public MarkupSafe 3.0.3
CPython 3.12 wheels from [PyPI](https://pypi.org/project/MarkupSafe/3.0.3/#files)
shows why RECORD and compatible tags alone cannot establish machine
identity. The ARM wheel has ELF machine 183; the actual x86 wheel has
62. A temporary control relabels only the ARM package declarations
and extension filename, reconstructs RECORD, and preserves the original
binary bytes. Nothing is installed, imported or redistributed.

| Selected wheel | Self RECORD/tags | pip x86 dry-run | ELF x86 |
| --- | --- | --- | --- |
| Genuine x86 | Pass | Accept | Pass |
| Temporary relabelled ARM | Pass | Accept | Reject |
| Genuine ARM | Pass | Reject | Reject |

Reproduce using the original checksum-pinned wheels:
```sh
python -B -m examples.wheel_elf_native_replay path/to/x86.whl path/to/aarch64.whl
```

Expected SHA-256 values are embedded in the replay. The original
public artifacts are not bundled. No claim is made about a defect in
MarkupSafe or pip: pip correctly uses the declared tags for its plan.

### Try the machine check without downloading a wheel

```sh
python -S -B -m examples.try_elf_machine
```

The install-free trial creates eight small **non-executable** synthetic
wheel-shaped ZIP fixtures in a temporary directory. All eight pass
existing self RECORD and matching tag checks. The explicit ELF gate
accepts matching x86 and ARM, rejects the relabelled ARM binary,
wrong target architecture, mixed hidden ELF header, non-ELF shared
object and absence of ELF, and refuses a truncated header. Sixteen actual
CLI verdicts are compared to independent expectations, and all fixture
bytes remain unchanged. There is no pip, network, package loading, or
installation. The real MarkupSafe control above is separate.
