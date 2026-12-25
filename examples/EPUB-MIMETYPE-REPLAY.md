# A matching ZIP payload manifest does not establish EPUB media identification

The [EPUB 3.3 OCF media type identification requirements](https://www.w3.org/TR/epub-33/#sec-zip-container-mime)
specify the first member and the storage method, extra fields and exact
content of the mimetype member. These are format requirements beyond a
manifest of the unpacked payload.

Run this optional, read-only-to-existing-files replay:

```sh
python examples/epub_mimetype_replay.py
```

It creates four small fictional archives in a temporary directory using
Python zipfile. All contain exactly the same four named members, with
the same uncompressed bytes and SHA-256 digests. The negative controls
alter only the packaging of the mimetype member. The replay also runs
the installed file and unzip commands on the generated fixtures.

Actual repeated results: CPython 3.12.16, file 5.46, Info-ZIP UnZip 6.00.

| Container | All member digests match | ZIP CRC and unzip test | Detected MIME (file) |
|---|---|---|---|
| Baseline | yes | pass | application/epub+zip |
| mimetype second | yes | pass | application/zip |
| mimetype deflated | yes | pass | application/zip |
| mimetype with extra field | yes | pass | application/zip |

The two runs produced identical JSON. The baseline mimetype has exact
ASCII content, no extra field and is uncompressed at offset zero.
The three controls each deliberately violate one packaging rule.
The observed MIME identification is specific to the installed file
version and these inputs.

For EPUB delivery, use an EPUB-aware validator such as
[EPUBCheck](https://www.w3.org/publishing/epubcheck/) in addition to
the member manifest and normal ZIP checks. This replay does not validate
the entire EPUB specification, assert full EPUBCheck conformance,
test an e-reader, or claim a new EPUB specification requirement.
It illustrates why delivery acceptance needs a format-specific contract.

## Independent conformance-check follow-up

The original four generated files were also tested with official
[EPUBCheck 5.4.0](https://github.com/w3c/epubcheck/releases/tag/v5.4.0),
OpenJDK 21.0.13.1, using the release distribution ZIP (SHA-256
33350c61038e71dfb3d45a76aed04bf5481e6d5500cb780f6e98db8bbd15a28c).
This release targets EPUB 3.4, whose media identification rules
also require an uncompressed mimetype member.

| Container | EPUBCheck exit | Diagnostics | Media member review |
|---|---:|---|---|
| Baseline | 0 | none | matched |
| mimetype second | 1 | PKG-006 | not first |
| mimetype deflated | 0 | none | not stored |
| mimetype with extra field | 1 | PKG-005 | extra field |

The baseline and deflated case returned exit 0 and empty JSON message
lists again on a second run. Independent inspection of both the ZIP
central directory and local header gave compression method 8 for the
deflated case; the exact decompressed mimetype bytes still matched.
This narrow compression-check behavior has already been reported
upstream [in issue #303](https://github.com/w3c/epubcheck/issues/303).
No new issue is implied by this replay.

To repeat with an installed EPUBCheck distribution, generate the four
fictional EPUB files in an empty temporary directory using the
`generate(path, case)` helper in the replay script. Invoke
`java -jar /path/to/epubcheck.jar fixture.epub --json report.json`
on each file and record its process exit status and diagnostics.

For an independent supplemental media-type contract:

```sh
python examples/epub_mimetype_review.py fixture.epub
python -m unittest discover -s tests -p test_epub_mimetype_review.py -v
```

Exit 0 means the checked member matched, 1 means a detected mismatch,
and 2 means review was unavailable. The checker reads a trusted
archive of at most 64 MiB; it never extracts, modifies, or executes
its members. It checks the targeted member, not the rest of the
publication; content is compared if its packaging checks pass.
Continue to use EPUBCheck for publication conformance.
