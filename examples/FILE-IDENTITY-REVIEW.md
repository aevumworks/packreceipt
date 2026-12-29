# Same file bytes do not establish independent edit behavior

Two paths may refer to the same filesystem object (hard links), or to
independent files containing identical bytes. PackReceipt's ordinary byte
receipt checks neither relation. For a local, settled, trusted POSIX folder,
declare the relationships that actually matter to the recipient:

```json
[
  {"paths":["master.txt","copy.txt"],"relation":"same"},
  {"paths":["master.txt","independent.txt"],"relation":"distinct"}
]
```

From the source checkout:

```sh
python -m examples.file_identity_review extracted approved-pairs.json
```

Exit 0 means every declared pair matches, 1 means some relationship
differs or a path is missing, and 2 means invalid or unavailable.
The check uses the reported device/inode pair for ordinary files on the
same host, rejects symbolic links and linked ancestors, and reports
relative names rather than inode numbers. It does not inspect content,
change any file, count undeclared links, or certify independence under
future edits, copy-on-write, remote filesystem semantics, or atomic
replacement by a specific editor. Use the normal byte receipt separately.

## Reproducible archive experiment

On Linux with GNU tar 1.35 and CPython 3.12.16, we created three fictional
files with identical bytes. The first two were hard links; the third was
independent. Both a GNU tar extraction and Python ZIP extraction passed
the same original PackReceipt byte manifest.

| Extracted package | Three paths and bytes | First two same file | In-place edit of master also changes copy |
| --- | --- | --- | --- |
| TAR | match | yes | yes |
| ZIP | match | no | no |

The third independent path remains unchanged in both experiments.
This is a deliberate synthetic packaging comparison, not an assertion
that preservation or separation is always preferable, or a claim about
all archive tools or filesystems. The explicit relation review accepts the
approved TAR topology, flags the changed ZIP topology, and can check
the opposite expectation if independent copies are intended. It never
performs the edit; the test performs one in a temporary fixture only.

```sh
python -m unittest discover -s tests -p test_file_identity_review.py -v
```

## Check whole groups and unlisted hard links

Pair rules can establish the relations between known files, but cannot
detect an additional link outside that list. For a settled POSIX folder
whose delivery contract explicitly calls for isolated link groups, use
the separate group reviewer:

```json
[["master.txt", "copy.txt"], ["independent.txt"]]
```

```sh
python -B -m examples.file_link_group_review extracted groups.json --closed
```

Each path appears exactly once. Paths in one group must refer to the
same file, and paths in different groups must refer to distinct files.
The optional `--closed` gate also checks the reported hard-link count:
it refuses when the count exceeds the number of declared paths sharing
that file. Without `--closed`, unlisted links are reported but do not
fail an otherwise matching partition. The receipt cannot identify the
location of unlisted links or establish that they are outside the root.
It never edits or reads file contents. Use a trusted, settled local
filesystem; no snapshot or concurrent mutation guarantee is made.

Native Linux regression: an additional hard link outside the fixture's
delivery directory leaves all three pair relations and file bytes
unchanged, but the closed policy reports one unlisted link. An in-place
edit through the outside link changes both approved aliases while leaving
the independent file intact. This is why byte receipts and even complete
pair comparisons alone cannot verify edit isolation. A 256-path roster
in 64 groups also passes without enumerating the 32,640 possible pairs.
Group classification uses one path lookup per declaration (plus ancestor
checks), not pairwise lookups; sorting is only for deterministic output.

```sh
python -m unittest discover -s tests -p test_file_link_group_review.py -v
```
