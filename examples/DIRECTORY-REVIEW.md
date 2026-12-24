# Same files, missing required output directory

PackReceipt's core receipt deliberately checks file paths and bytes, not
empty directories. This separate example checks declared directory paths
when they are an explicit precondition of a delivered workspace.

A real local replay uses a fictional folder containing `assets/note.txt`
and an empty `receipts/` directory. Python's `zipfile` creates two archives:
one from regular file entries only, one with explicit directory entries.
Both are extracted using Python's standard library. With CPython 3.12.16
on Linux, the actual PackReceipt file receipt accepts both extracted
folders (one unchanged file), correctly answering its file-level question.
But the documented PackReceipt CLI requires an existing output parent:

| Extraction | File verification | `receipts/` directory | Actual scan writing into `receipts/` |
| --- | --- | --- | --- |
| File-only ZIP | Pass | Missing | Exit 2 |
| Explicit directory entries | Pass | Present | Exit 0 |

If you need a pre-created directory, define a JSON list of required
relative directory paths (for example `["receipts"]`) and run from the
source repository root:

```sh
python -m examples.directory_review ./received required-directories.json
```

Exit 0 means all declared directories are present on the current host;
1 means missing or not a directory; 2 means review could not be completed.
The example never creates or changes directories, does not traverse
unlisted contents, does not validate permissions or emptiness, and does
not promise exact case-sensitive matching on every filesystem. It uses the
existing relative-path validator, refuses linked paths, and requires a
stable trusted local tree (not a sandbox for an adversarial filesystem).
The core file receipt remains unchanged. The list is limited to 500 paths
and 1 MiB. Directory paths themselves may be sensitive.

Reproduce both trusted synthetic ZIPs and the actual CLI precondition:
`python -m unittest discover -s tests -p test_directory_review.py -v`.
