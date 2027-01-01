# Prepared metadata delivery

An editable package can build successfully while dropping its prepared external dependency declarations. Compare an independently pinned prepared METADATA file with the wheel directly, without importing the package or extracting it:

```sh
python examples/wheel_prepared_metadata_receipt.py prepared/METADATA result.whl --require-prepared-sha256 <approved-sha256>
```

Exit 0 means package name/version and the exact multiset of Requires-External values agree; 1 means a mismatch; 2 means unavailable evidence. This checks only the selected declarations, not full PEP 660 compliance, dependency availability, RECORD, or installation behavior.

[setuptools issue 5430](https://github.com/pypa/setuptools/issues/5430) described a direct metadata-directory discrepancy. On CPython 3.12 with setuptools 84.2.0 and 84.2.1, both versions produced 12 real wheels each (normal/editable, direct/parent directory, three external declaration rosters). All three normal-direct and three editable-parent controls passed; all three direct editable builds lost the declarations. All three normal-parent builds wrote the declarations into a nested dist-info member rather than root METADATA and were rejected as unavailable. Data are invented; Graphviz and Ghostscript are metadata values only, not installed or invoked. Reproduce with `python examples/wheel_prepared_metadata_native.py`. The parent directory control is diagnostic, not a recommendation to deviate from the standard frontend contract.
