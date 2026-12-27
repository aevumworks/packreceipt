# Measure the EPUB declaration review's scope against W3C navigation examples

The [W3C EPUB tests](https://github.com/w3c/epub-tests) are authored to support
specification implementability testing, including reading-system interaction.
They are not PackReceipt's test corpus. This independent replay selects all
nine `tests/nav-*` directories at the [pinned public revision](https://github.com/w3c/epub-tests/tree/dbbe050e4c68311514fbd36bf513376598747e0b/tests).
Only those 55 files (507,474 bytes) were read, after checking exact Git blob IDs
and SHA-256 from the [source roster](epub-w3c-navigation-sources.json).
No upstream test or image is included in this project.

| W3C sample | Spine available | TOC declaration available |
|---|---|---|
| nav-access | Yes | Yes |
| nav-activation | Yes | Yes |
| nav-non-text_img | Yes | Unavailable: non-text label |
| nav-non-text_img_title | Yes | Unavailable: non-text label |
| nav-spine_in-spine | Yes | Yes |
| nav-spine_in-spine-hidden-toc-css | Yes | Yes |
| nav-spine_in-spine-hidden-toc-html | Yes | Yes |
| nav-spine_in-spine-no-list-style | Yes | Yes |
| nav-spine_not-in-spine | Yes | Yes |

**Available does not mean correct or conformant.** The scoped command can
inspect 7/9 TOC declarations and 9/9 spine declarations; the two non-text
labels are deliberately unsupported. It does not test whether a hidden TOC
is presented to the reader, whether a link is activatable, whether alt/title
text is rendered by a reading system, or any accessibility requirement.
No W3C test is declared passed or failed by this table.

Separately, this replay creates three locally modified copies of the
`nav-activation` sample in a temporary directory. The approved labels and
all non-navigation member bytes remain unchanged. An identical copy passes
with exit 0, a copy with the two destinations reversed (same labels and
equal spine) yields exit 1, and a missing target yields exit 2 (unavailable).
These three are our own controls, not W3C test cases. The original pinned
files are rechecked unchanged.

## Reproduce with an independently obtained public source tree

The replay itself is offline and accepts the root of a local source checkout.
One way to obtain only the necessary files:

```sh
git clone --depth=1 --filter=blob:none --no-checkout https://github.com/w3c/epub-tests.git w3c-epub-tests
git -C w3c-epub-tests fetch --depth=1 --filter=blob:none origin dbbe050e4c68311514fbd36bf513376598747e0b
git -C w3c-epub-tests checkout FETCH_HEAD -- tests/nav-access tests/nav-activation tests/nav-non-text_img tests/nav-non-text_img_title tests/nav-spine_in-spine tests/nav-spine_in-spine-hidden-toc-css tests/nav-spine_in-spine-hidden-toc-html tests/nav-spine_in-spine-no-list-style tests/nav-spine_not-in-spine
```

From the PackReceipt source directory:

```sh
python -B -m examples.epub_w3c_navigation_scope --w3c-root /path/to/w3c-epub-tests
python -B -m unittest discover -s tests -p test_epub_w3c_navigation_scope.py -v
```

All files used in the replay must match the retained SHA-256 and Git blob
roster; an altered source is rejected. Only the explicitly pinned files are
packaged locally, in temporary ZIPs; do not redistribute the copies.
The resulting [observed JSON](epub-w3c-navigation-observed.json) is
independent of local ZIP mtimes. Core CI exercises the roster and integrity
guards without accessing the upstream repo. The full external sample replay
was separately run on the selected source files rather than assuming that
green core CI demonstrates W3C coverage. The original fixtures remain subject
to their upstream terms. This is a limited scope measurement, not a standards
conformance or EPUB reading-system claim.
