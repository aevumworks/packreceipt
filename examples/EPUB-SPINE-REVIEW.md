# Check an EPUB reading-order declaration independently of ZIP completeness

A complete ZIP listing is not proof of a complete book. In a native Pandoc
3.1.11.1 experiment, an original two-chapter Markdown document was exported to
EPUB 3. Each synthetic alternative changed only the package document (OPF),
retaining all other payload bytes and the full ZIP inventory. All six archives
passed CRC and Pandoc returned success when extracting plain text:

| Candidate | Actual chapter markers read by Pandoc | Spine receipt |
| --- | --- | --- |
| Correct | NORTH, SOUTH | Match |
| Manifest IDs renamed consistently | NORTH, SOUTH | Match |
| Swapped | SOUTH, NORTH | Difference |
| Omitted first chapter from spine | SOUTH | Difference |
| Duplicate first reference | NORTH, NORTH | Difference |
| First chapter marked non-linear | SOUTH | Difference |

The markers are invented. The result is about this reader and these inputs,
not a claim that all EPUB readers have identical navigation behavior; a
non-linear reference may be intentional. The independently approved order is
the criterion, not an assumption that all chapters must be linear.

## Review a trusted small delivery

From the source directory, Python 3.10+ (standard library only):

```sh
python -B -m examples.epub_spine_review approved.epub delivery.epub
```

Exit 0 means the ordered resolved local XHTML spine member paths and their
linear declarations are equal. Exit 1 means they differ. Exit 2 means the
comparison is unavailable. Both files are read-only. The approved copy must
have been separately retained before delivery; this does not validate its
correctness or authenticity.

The intentionally narrow reviewer accepts UTF-8 EPUB 3.0 container and
package documents with one package root, plain relative local member references
and no fallback, escaped, remote, query, fragment or traversal spine references.
Ambiguous archive members, unresolved references, XML base/DTD/entity and
unsupported encodings are refused. Limits: 64 MiB archive, 100,000 members,
2 MiB per inspected XML member. It does not extract archives, open linked
resources, verify the MIME header, chapter bytes, styles, fonts, TOC, navigation,
metadata, page-progression direction or rendered appearance, and is not an
EPUB validator. Use the separate [media identification review](EPUB-MIMETYPE-REPLAY.md)
and [ZIP byte receipt](ZIP-MANIFEST-REVIEW.md) for their respective checks.
A content change within the same chapter path can pass this declaration review.

## Reproduce

Install Pandoc with EPUB3 output and EPUB input support, then run:

```sh
python -B -m examples.epub_spine_replay
python -B -m unittest discover -s tests -p test_epub_spine_review.py -v
```

The [retained observed JSON](epub-spine-observed.json) preserves the marker
sequences, the separate ZIP inventory/CRC evidence, the independent declaration
comparison, and original-source preservation. The replay creates only fictional
files in a temporary directory; no user book is modified.
