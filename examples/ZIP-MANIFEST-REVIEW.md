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

## Actual GitHub source archive, with an explicit root directory

Many source ZIPs introduce a top-level folder. If the intended root
is known, explicitly supply one exact root component; never guess
which prefix should be removed:

```sh
python -m examples.zip_manifest_review approved.json delivery.zip --strip-prefix delivery
```

All members must be under that one root; a non-directory root entry,
an entry outside it, or an absent root is refused. The report includes
the supplied prefix. This changes only the comparison names, never
the archive or any extracted filesystem.

A related source-only example derives the approved manifest directly
from file blobs in a separately pinned local Git commit:

```sh
git clone --depth 1 --branch v0.1.0-beta.2 https://github.com/aevumworks/batchreceipt.git approved-source
python -m examples.git_tree_zip_review approved-source f6d3417c9d0002b6621a5450b5d01d4043ddb0cc github-source.zip --strip-prefix batchreceipt-0.1.0-beta.2
```

Download `github-source.zip` independently from the official
[BatchReceipt beta.2 source archive](https://github.com/aevumworks/batchreceipt/archive/refs/tags/v0.1.0-beta.2.zip).
Do not choose the approved commit by inspecting only the received ZIP.
This command reads the trusted local Git object tree, not working-tree
files, without extracting the ZIP or running repository code.

Actual observation from the independently downloaded GitHub source ZIP
and local Git 2.56.1 checkout of the exact approved commit above:

| Check | Result |
| --- | --- |
| Git commit blobs | 114 ordinary files, 447,736 bytes |
| GitHub archive | 119 members, including 5 directory entries |
| ZIP internal CRC | pass |
| Exact indicated root | all 114 path/size/SHA-256 values match |
| No root mapping | 114 missing plus 114 unexpected; exit 1 |
| Wrong explicit root | refused; exit 2 |

The observed ZIP download was 193,086 bytes (SHA-256
`0731fe9614ee8b53ff3c62626acb37816c7fe0986f682ac455e34247469b3dba`).
The generated archive may be repackaged later without changing the
matching file bytes. This is the GitHub-generated source ZIP, not
the portable application or other uploaded release asset.

The Git check requires a full literal 40-character approved commit
SHA and only ordinary Git file blobs (regular and executable modes).
It compares bytes, not modes or source identity signatures. It
deliberately rejects Gitlinks and nonordinary modes; separately use
the LFS and Gitlink examples for those delivery contracts. Any
intentional export-ignore/export-subst, hydrated LFS object or other
transform can differ from the raw tree; the check neither infers
nor approves such exceptions. This is not a GitHub defect or an
authentication guarantee. Both downloaded ZIP and local Git objects
remain unchanged.

## Optional executable metadata receipt

Content equality does not establish that a source archive still declares
a script executable. For a ZIP created from an independently approved Git
tree, add `--require-executables` to the pinned-commit review:

```sh
python -m examples.git_tree_zip_review checkout COMMIT_SHA source.zip --strip-prefix source --require-executables
```

Replace `COMMIT_SHA` and the root component with their actual approved
values. This checks only Git mode `100755` entries: the ZIP must explicitly
declare a regular UNIX file with its owner-execute bit set. Missing or
insufficient metadata is reported as `executable_metadata_missing`.
It is not a check of all mode bits, permissions after extraction, the
target user's authority, or whether the script actually runs.

The regression uses a real local Git archive containing two invented
text files, one of which has Git mode 100755. A second ZIP repacks the
identical bytes and paths with ordinary nonexecutable file metadata:

| Archive | Byte/path receipt | Required executable receipt |
| --- | --- | --- |
| Native Git ZIP | matched | matched |
| Same files, repacked ZIP | matched | entry.sh metadata missing |

Both files are hashed and neither archive is extracted or modified.
The ordinary content receipt remains the default. Only use the new
option when executable metadata is part of the delivery contract;
this is a current-source review, not a released feature.

The byte-equivalence fixture uses local `core.autocrlf=false` to
isolate metadata. An additional control enables `core.autocrlf=true`
and `core.eol=crlf` in that disposable Git repository. Git's actual
ZIP then stores CRLF instead of the approved LF blob bytes, and
both file sizes differ. The content check correctly rejects both;
the executable metadata remains present. A configured archive
conversion is not evidence of a missing execute bit, and it is
not silently normalized by the exact-byte receipt.

## Intentional export policy is different from raw Git tree identity

The [Git archive documentation](https://git-scm.com/docs/git-archive#_attributes)
describes `export-ignore` and `export-subst`. A new local
fixture commits four ordinary files including an attribute file:
one text file is intentionally excluded, and one release revision
placeholder is replaced with the independently pinned commit SHA.
Actual Git archive produces three files with valid internal CRCs.

| Independently declared reference | Observed archive acceptance |
| --- | --- |
| Raw Git blob tree (4 files) | rejected: one missing file, one size difference |
| Explicit fixture export policy (3 files) | matched: all paths and SHA-256 |
| Same three files, wrong same-length revision text | rejected: one digest mismatch |

The second reference is built from the known intended file list and
pinned commit, not from the received archive. No automatic attribute
interpretation is added: choose the raw-tree contract for raw blobs,
or a separately approved manifest when exporting intentionally changes
distribution contents. The ordinary exact-byte checker must not
silently waive those differences. All ZIP comparisons in this fixture
operate without extraction or mutation of the input artifacts.

For a separately approved executable-path requirement, add
`--require-executable run.sh` (repeatable). The same content can have a
different Unix file mode. See the [native Git ZIP and TAR comparison](TAR-TRANSPORT-REPLAY.md#require-an-independently-approved-executable-path).

## Legacy Unicode alternate names: a reader compatibility boundary

The ZIP specification [PKWARE APPNOTE §4.6.9](https://pkware.cachefly.net/webdocs/casestudies/APPNOTE.TXT)
defines an alternate UTF-8 member name in extra field 0x7075, with version
and a CRC of the primary name. This differs from ordinary bit-11 UTF-8
member names. The current review checks the name interpretation provided
by Python's `zipfile` and refuses a discrepancy between original and
effective names.

The [read-only compatibility replay](zip_unicode_name_replay.py) originally built
three invented regular single-member stored archives with identical
three-byte data. It compares the actual reader name, CRC/payload, and
CLI result against two independent manifests: ASCII `docs/cafe.txt`
and Unicode `docs/café.txt`. No archive is extracted.

```sh
python -B -m examples.zip_unicode_name_replay
```

Historical local CPython 3.12.16 results in
[observed JSON](observed-zip-unicode-cpython312.json):

| ZIP name declaration | Original → effective | ASCII manifest exit | Unicode manifest exit |
| --- | --- | ---: | ---: |
| Plain ASCII | cafe → cafe | 0 | 1 |
| Direct UTF-8 | café → café | 1 | 0 |
| Valid 0x7075 alternate | cafe → café | 2 | 2 |

All three payload/CRC controls pass. The Unicode alternate is held as
unsupported by the existing review even though its payload is readable.
The first hosted matrix [run 52046053284](https://github.com/aevumworks/packreceipt/actions/runs/52046053284)
confirmed that the *previous* receipt accepted the ASCII manifest for
the alternate-name fixture on [Python 3.10.22](observed-zip-unicode-cpython310.json)
(exit 0/1), while Linux 3.12.16 and [Windows 3.12.10](observed-zip-unicode-windows312.json)
returned 2/2. All three native readers reported the same payload CRC
and the same three archive fingerprints. These are archived observations
of the old policy, not the current expected CLI result.

### Consistent unsupported boundary

The optional ZIP receipt now explicitly refuses 0x7075 in either the
central entry or its local header even if the effective and primary
names are identical. It reads bounded local header/name/extra metadata
only, checks extra-field framing (including malformed trailing bytes),
and imposes a 16 MiB combined extra-metadata budget. No alternate
name is chosen and no member is extracted. Direct UTF-8 and valid
unrelated extra metadata remain supported. The replay now includes
central-only, local-only, same-name alternate, and a direct UTF-8
timestamp-extra control. The [new local result](observed-zip-unicode-policy312.json)
shows exit 2 against both manifests for each alternate-name fixture;
the ASCII, UTF-8, and timestamp controls still match the correct manifest.
CI requires this same conservative result under its actual interpreters.

This deliberately narrows the accepted archive subset: re-export with
unambiguous direct UTF-8 for a suitable receiver, then use the original
approved manifest. It is not a general ZIP parser, archive security
audit, proof about every extractor, or permission to silently rename
files.
