# Check both EPUB 3 contents links and the referenced legacy NCX separately

A book may retain its complete chapter inventory and reading order but point
its contents entries at the wrong chapters. The [EPUB 3.3 specification](https://www.w3.org/TR/epub-33/)
defines the navigation document and distinguishes the older NCX reference.

In a native Pandoc 3.1.11.1 export of two invented chapters, six candidates
retained every member name, passed ZIP CRC, retained the approved spine
declarations, and produced identical Pandoc EPUB-to-plain-text chapter content.
Only navigation declarations were changed.

| Candidate | EPUB TOC comparison | Referenced NCX comparison | Receipt exit |
|---|---|---|---|
| Correct | Equal | Equal | 0 |
| Modern TOC targets swapped | Different | Equal | 1 |
| Legacy NCX targets swapped | Equal | Different | 1 |
| Both targets swapped | Different | Different | 1 |
| Existing section fragment selected | Different | Equal | 1 |
| Missing section fragment | Unavailable | Unavailable | 2 |

The two unchanged chapter members contain separate NORTH and SOUTH markers;
labels remain unchanged in the swapped controls. Selecting a different valid fragment may
be intentional and semantically equivalent; the exact declaration change
requires review, not a claim of a broken link. This experiment does not run
or make assertions about a reading system's interactive TOC or rendering.

## Review trusted small local EPUBs

```sh
python -B -m examples.epub_navigation_review approved.epub delivered.epub
```

Python 3.10+ standard library. Exit 0 reports equality of ordered simple
text labels, resolved local XHTML target member paths, optional literal
fragments and nested hierarchy in the declared EPUB TOC and the NCX if
referenced by the spine. Exit 1 reports a difference, exit 2 incomplete
evidence. One absent NCX is distinct from a present NCX. Both input files
are read-only and no URI is fetched. An independently approved source is
required.

Scope: one EPUB 3.0 package root, XHTML spine, one declared navigation document
and one TOC, nested ordered lists with simple direct textual links, optional
referenced NCX with nested navPoints. Fragment checks require a unique literal
ID in a local target XHTML document; no URI escapes, external links, traversal,
query parameters, XML base, complex labels, alternate fallback or external
DTDs. The simple literal HTML doctype is permitted only for XHTML. Archive
limit 64 MiB, 100,000 members, 2 MiB per XML member, up to 64 fragment-target
XML documents and hierarchy depth 32. This is not an EPUB validator, browser
navigation test, file-content equality proof, font/image/style or accessibility
audit. It does not review other nav categories or nonreferenced NCX files.
Use [spine order review](EPUB-SPINE-REVIEW.md) and an independent [byte receipt](ZIP-MANIFEST-REVIEW.md)
as separate evidence.

## External sample scope (not conformance)

The [nine pinned W3C navigation samples](EPUB-W3C-NAVIGATION-SCOPE.md) exercise the scoped declaration reviewer on public test sources: all nine spine declarations and seven TOCs are available; two non-text labels explicitly remain unavailable. A separate local mutation of the official navigation activation fixture retains all non-navigation bytes while reversing the two targets. Availability is not a claim about reading-system test success.

## Reproduce

Install Pandoc with EPUB3 export/import support, then:

```sh
python -B -m examples.epub_navigation_replay
python -B -m unittest discover -s tests -p test_epub_navigation_review.py -v
```

The [observed JSON](epub-navigation-observed.json) records actual Pandoc
body equality, ZIP integrity, independent spine results, and CLI tri-state.
All fixtures are invented and removed after the replay; approved source bytes
are unchanged. Fixture mutation handles both chapter-only URLs and URLs with
existing heading fragments: it swaps complete targets and selects a separately
created valid anchor for the fragment control. The production receipt is
unchanged by this replay correction.
