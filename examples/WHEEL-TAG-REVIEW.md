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
