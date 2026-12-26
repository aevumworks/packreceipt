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

## Control characters must survive HTML presentation too

A POSIX filename can literally contain a carriage return or line feed.
The file receipt preserves those different relative paths, but placing
raw CR and LF in HTML causes a further representation boundary. In a
synthetic native `lxml.html` parser replay, the previous report serialized
`A\rB.txt` and `A\nB.txt` into identical parsed path text **and** search
attributes, even though the manifest kept them distinct. A tab and an
ordinary space were additional controls. This is an HTML parser result,
not a screenshot or a universal filesystem guarantee.

The development report now uses visible `\r`, `\n`, `\t`, and `\uXXXX`
escapes for control characters, line/paragraph separators and the Unicode
bidi controls in relative paths. Backslash is already excluded from this
manifest's portable path syntax, so those escape spellings cannot be an
ordinary path's literal backslash sequence. The exact underlying JSON
paths, path comparisons, SHA-256 values and counts remain unchanged.
Ordinary Unicode filenames and spaces are not normalized or rewritten.
The report's path fields use pre-wrapped whitespace, and filters can
search the visible escape spellings. The file detail and repeated-content
path lists use the same display representation. This is not a guarantee
against all visually similar Unicode names or a claim about browser
rendering, and the old published zipapp is unchanged.

With a native lxml HTML parse of the updated report, all five test paths
(`A\rB.txt`, `A\nB.txt`, `A\tB.txt`, `A B.txt`, `A\u202eB.txt`) had
five distinct path labels and search attributes. A disposable Linux directory
containing those five actual files also produced five distinct parsed
search values from the ordinary folder scanner. The existing Node filter
logic independently found exactly the corresponding row for each typed
escape query. The regression also verifies no change to the input
comparison object. Run:

```sh
python -m unittest discover -s tests -p test_report_search.py -v
```

### Actual portable report browser acceptance

The browser-specific replay builds a fresh development zipapp, scans
five real POSIX filenames plus an unchanged control, and generates the
self-contained HTML report with the actual portable CLI. It opens only
that synthetic local report in an installed Chrome/ChromeDriver session.
The predeclared requirements are five initially visible changes, one
visible result for each of the five distinct escape queries, clickable
expanded details containing the same displayed label, zero results for
an absent name, six visible rows after selecting the All filter, and five
after returning to Changes. The report and JSON receipt must remain
byte-identical after the browser closes. No visual screenshot quality,
other browser engine or actual Windows filename handling is asserted.

```sh
python -B examples/report_browser_replay.py --fixture-only
# With local Chrome, matching ChromeDriver, Selenium 4.37.0:
python -B examples/report_browser_replay.py
```

`--fixture-only` exercises the real portable app but explicitly reports
that the browser was not executed. The hosted Linux/Python 3.12 workflow
requires the browser step; a missing browser cannot count as success.

The actual hosted browser run on the exact source revision
[`94c8961`](https://github.com/aevumworks/packreceipt/tree/94c89610680ffb606a452fd5eff4be97b9260bd3)
used Chrome 159.0.8154.58 ([CI run 51945432043](https://github.com/aevumworks/packreceipt/actions/runs/51945432043),
[Linux/Python 3.12 job](https://github.com/aevumworks/packreceipt/actions/runs/51945432043/job/160605207616)).
The [frozen observed JSON](observed-report-browser.json) is the actual
reported values from that job's output, not a simulated browser result:

| Interaction | Visible rows |
| --- | ---: |
| Initial Changes | 5 |
| Each of the five typed escape queries | 1 |
| Nonexistent name | 0 |
| All | 6 |
| Changes again | 5 |

Each actual query's visible label matched exactly, the detail disclosure
opened and closed, and the last assertions comparing report/receipt bytes
also passed. This records a successful local-file browser replay on one
hosted Linux Chrome build; it does not claim behavior on other engines
or visual equivalence. An offline regression checks the recorded values,
while the required native browser step independently reruns the fixture.
