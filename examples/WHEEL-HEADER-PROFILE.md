# A wheel's RECORD can match while its metadata parser rejects it

[packaging #1661](https://github.com/pypa/packaging/issues/1661) discusses
inconsistent handling of trailing header whitespace. The maintainer
notes that the metadata specification does not settle this explicitly;
the author already has a proposed fix. This is not a universal
compliance rule or a duplicate upstream patch.

The opt-in receiver checks an explicit single-line metadata house style:
no trailing ASCII space/tab on header lines. It first verifies the
wheel's own RECORD, then reads the unique bounded METADATA member and
reports affected header names/line numbers and trailing byte counts.
The separate optional native parser observation reports actual packaging
admission. A good RECORD is not evidence of metadata acceptance. Body
whitespace is not checked or changed. Folded headers are outside this
narrow profile. The tool does not rewrite any wheel or install any code.

```sh
python -S -B -m packreceipt.wheel_header_profile example.whl
# Optional additional packaging validator:
python -B -m packreceipt.wheel_header_profile example.whl --native
```

Exit 0 profile (and native parser when requested) passes, 1 discrepancy,
2 unavailable. Neither mode establishes installability or dependency
resolution; use the ordinary wheel review as well.

Actual packaging 26.3 and 26.4 each checked 72 synthetic wheels:
12 header names × no suffix, space, tab × LF/CRLF. All RECORDs
verify. Each parser rejects 16 cases (Metadata-Version, Name,
Provides-Extra, Dynamic), accepts 32 whitespace-bearing cases and all
24 clean controls. The explicit house profile rejects all 48 whitespace
cases, not because every one is invalid under the specification.
The complete synthetic native replay is available below; the summary
includes its deterministic ordered report digest.

```sh
python -B -m examples.wheel_header_profile_replay --summary
```

[26.3](wheel-header-263-summary.json), [26.4](wheel-header-264-summary.json).
