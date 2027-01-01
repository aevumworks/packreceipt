# Check a recursive MANIFEST rule before removing repeated traversal

[Setuptools #5437](https://github.com/pypa/setuptools/issues/5437)
reports that a leading recursive component is repeated internally.
The final file membership can be correct while intermediate
traversal and allocations are unnecessarily expensive.

Actual Setuptools 84.2.0 and 84.2.1 each processed 15 invented
ordinary-file trees/rules: five depths (0,1,3,6,9) × three
patterns. For the selected rules `recursive-include pkg **`,
`recursive-include pkg **/*.txt` and `recursive-include pkg **/*.bin`,
the corresponding candidate rules with `*`, `*.txt`, and
`*.bin` preserved the independently enumerated input membership
in every case and eliminated repeated intermediate occurrences.
After native sort/dedup each final roster also matched.
Both version captures matched byte for byte. This tests only these
ordinary regular-file trees, not hidden-file, symlink, path encoding,
all glob semantics, or combined MANIFEST rule ordering.

A separate actual 3,600-file tree with nine levels produced
21,600 intermediate entries for the original rule
(18,000 repeated occurrences), versus 3,600 for the candidate.
In seven alternating repetitions on one local filesystem,
the 84.2.1 median time including sort/dedup was 1,069 ms vs
246 ms (about 4.3×). This is a local timing, not an upstream
patch, a universal speed guarantee, or a claim about Ansible.

## Independently check your proposed change

Record the explicitly approved unique literal relative POSIX
member paths in a JSON array. Capture the intermediate baseline
and candidate lists independently from the real build or isolated
manifest processing, including repeated entries. The read-only
tool compares membership separately from occurrence multiplicity:

```sh
python -S -B recursive_manifest_roster.py approved.json baseline.json candidate.json --require-approved-sha256 APPROVED_DIGEST
```

Run from `examples`. Exit 0 means both sets match the independently
approved roster (duplicates remain visible as counts);
1 means a missing/extra member in either result; 2 means
invalid or unavailable data. It accepts up to 500,000 entries per list
and 64 MiB per file. It does not inspect actual file contents,
order, wheel bytes, extract archives, rewrite MANIFEST automatically
or infer the rules that a producer executed. Inspect the actual
project's membership separately before approving a change.

```sh
python -B recursive_manifest_native.py
python -B recursive_manifest_native.py --benchmark
python -S -B -m unittest test_recursive_manifest_roster
```

[Actual native roster](recursive-manifest-observed.json) ·
[Local timing capture](recursive-manifest-benchmark.json).
