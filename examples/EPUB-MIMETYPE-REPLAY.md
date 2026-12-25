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
