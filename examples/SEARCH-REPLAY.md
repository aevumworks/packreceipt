# Exact file names must remain searchable

The folder report originally case-folded path text in Python, while
the JavaScript filter lowercased the user's query. Those are different
Unicode operations. For example, the stored key for `Straße` became
`strasse`, and typing the exact displayed name failed to match.

The current source keeps the previous folded key and, where different,
also supplies the original escaped path text. Both keys are compared
using the existing JavaScript lowercasing operation. This preserves
the previously working folded spelling and makes the literal name
searchable. Manifest paths, comparisons, hashes and existing filters
are not changed. This is not a general locale-aware collation engine.

The regression generates a real report from a synthetic comparison,
parses its HTML attributes and runs the shipped `report.js` in Node
24.24.0 using a small fake DOM for its event and filter methods.

| Search query | Before | After |
| --- | ---: | ---: |
| Straße & Notiz.txt | 0 | 1 |
| STRASSE & NOTIZ.TXT | 1 | 1 |
| 海报.txt | 1 | 1 |
| OLD-ß.txt (before a move) | 0 | 1 |
| NEW-ß.txt (after a move) | 0 | 1 |
| ǰ.txt | 0 | 1 |
| no such name | 0 | 0 |

```sh
python -m unittest discover -s tests -p test_report_search.py -v
```

Requires Node.js for the optional regression. All input names and
contents are generated locally. This establishes the filtering logic,
not a browser accessibility, layout or performance verdict. The
released v0.1.0 asset remains unchanged.

The local reproducible-build test also invokes the generated zipapp
from outside its source directory, using Python isolated mode. Its
two-file verification fixture changes the contents of `Straße.txt`,
then checks that compact HTML lists the changed path with both search
keys while the JSON report retains both files. This checks packaging
as well as source behavior:

```sh
python -m unittest discover -s tests -p test_repro_build.py -v
```

The build artifacts in this test stay temporary; no release assets
are replaced.
