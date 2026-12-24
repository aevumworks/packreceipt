# Archival package validation and exact folder delivery are different questions

[BagIt](https://www.rfc-editor.org/rfc/rfc8493.html) is an established
standard for archival file packages, with payload manifests and optional
checksummed tag metadata. Use a supported BagIt implementation for that
format. PackReceipt is not a BagIt implementation and does not replace
its package-structure, manifest or archival rules. It can independently
record a fixed whole-folder delivery snapshot without rearranging files.

This closed experiment creates one fictional bag using the Library of
Congress [bagit-python 1.9.0](https://pypi.org/project/bagit/1.9.0/)
implementation, then compares three separately modified copies to the
original folder snapshot. The ordinary optional reviewer note is a
separate tag file outside the payload. RFC 8493 permits additional tag
files; where a tag manifest exists the standard recommends including the
other tag files. The observed acceptance of the optional note does not
mean omitting it from a manifest is best archival practice.

```sh
python -m pip install bagit==1.9.0
python -m examples.bagit_scope_replay
python -m unittest discover -s tests -p test_bagit_scope_replay.py -v
```

Actual full BagIt validation and PackReceipt comparison on CPython 3.12.16:

| Fictional package | bagit-python validation | Exact initial folder match |
| --- | --- | --- |
| Unchanged bag (5 files) | Pass | Pass |
| Additional optional reviewer tag | Pass | No: 1 added |
| Additional payload file | Fail | No: 1 added |
| Changed listed `bag-info.txt` | Fail | No: 1 modified |

An added reviewer note may be a legitimate change, not a defective bag.
The separate delivery snapshot flags that change for review when the
contract was an exact copy of the earlier folder. Choose the review
contract before transfer. This is not a BagIt conformance suite, security
weakness or authenticity claim. BagIt and PackReceipt each answer distinct
questions here; neither authenticates a receipt or substitutes for a
trusted source/version. All data is fictional and temporary.
