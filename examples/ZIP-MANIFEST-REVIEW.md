# Check a delivered ZIP against the approved folder without extracting it

An internally valid ZIP can omit an approved file, include an unexpected
file, or contain changed content. In the ordinary document/asset handoff
case, check the actual ZIP members against the sender's previously
approved PackReceipt manifest, not against a file list reconstructed from
the received archive itself.

From a source checkout, with a trusted, settled folder and trusted local
ZIP, using the same relative archive layout:

```sh
python -m packreceipt scan ./approved --out ./approved.json
python -m examples.zip_manifest_review ./approved.json ./delivery.zip
```

Exit 0 means every ordinary file member has the exact approved relative
path, byte count and SHA-256. Exit 1 reports missing/unexpected files or
size/hash mismatches. Exit 2 refuses an ambiguous or unsupported
archive or a failed read. Extra members are reported but never opened.
Explicit directory entries are not part of the byte manifest; duplicate
member identities and file/directory conflicts are refused rather than
choosing an arbitrary entry.

Actual CPython 3.12.16 ZIP replay on two invented files, including a
Chinese name:

| Archive | Internal ZIP CRC check | Manifest receipt |
| --- | --- | --- |
| Complete | pass | match |
| One missing | pass | missing |
| Same-size changed text | pass | digest mismatch |
| Shorter text | pass | size mismatch |
| Unexpected extra | pass | unexpected |

A separate actual Git 2.56.1 archive produced from the two-file
approved tree contained an explicit directory entry and both ordinary
files. The receipt matched without extraction. Another invented ZIP
with two entries for one ordinary text filename had both entries
readable with valid CRCs, but the manifest receipt refused the ambiguous
membership. No extraction behavior or third-party archive handling is
tested. See Python's [ZIP handling documentation](https://docs.python.org/3/library/zipfile.html#zipfile.ZipFile.testzip)
for the separate internal check.

```sh
python -m unittest discover -s tests -p test_zip_manifest_review.py -v
```

This optional local source example accepts ordinary trusted ZIP files
only. It is not a general archive parser, an extractor, a security
scanner, a signature checker, or evidence of compatibility with every
recipient filesystem. It refuses encrypted/unsupported member types
and invalid paths, limits both planned/ZIP size to 256 MiB, expected
members to 64 MiB, and ZIP entries and manifest files to 10,000 each.
It detects ordinary archive metadata changes during review but does
not provide an atomic snapshot; stop other writers. It does not verify
empty directories, file modes, archive provenance or undeclared
member contents. It writes no files and never extracts or executes
archive contents. Relative names in the report can be private.
