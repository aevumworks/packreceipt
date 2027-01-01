# Optional dependency extra names can collide before relocking

[PEP 685](https://peps.python.org/pep-0685/) defines extra-name
normalization, coalescing punctuation runs and ignoring case. The
[pyproject specification](https://packaging.python.org/en/latest/specifications/pyproject-toml/#dependencies-optional-dependencies)
ties optional-dependency keys to distribution extras.
[Poetry #11471](https://github.com/python-poetry/poetry/issues/11471)
reports that an alternative spelling supplied to `add --optional`
can create a second normalized key. The reporter has a proposed fix;
this study is independent and does not claim an upstream merge.

Actual Poetry 2.4.3 and 2.5.4 CLI runs used two invented local path
packages, no installation of the project and no package-index resolution
for the fixture dependencies. For each version, we ran four
`add --optional ... --lock` commands followed by `lock`:

| Requested name (initial key: dev_tools) | After add | After relock |
| --- | --- | --- |
| dev_tools | One declaration, both members | Both members |
| dev-tools | Two equivalent declarations, both locked | First member absent |
| DEV_TOOLS | Two equivalent declarations, both locked | First member absent |
| dev.tools | Two equivalent declarations, both locked | First member absent |

Both versions had identical outcomes. Six of eight independently
created project cases had duplicate normalized extra names immediately;
each then lost the first direct lock extra member on the next lock
command. The two exact-spelling cases remained intact.

## Check an approved project and the delivered lock

Requires Python 3.11+; no Poetry, network or third-party library
is needed to read the files. Compute the approved project SHA-256
separately before reviewing the delivered lock.

```sh
cd examples
python -S -B poetry_extra_roster.py pyproject.toml poetry.lock --source-sha256 APPROVED_SHA256
python -S -B -m unittest test_poetry_extra_roster
```

The receipt compares normalized extra names and **direct dependency name
membership**, retaining the original spellings so two aliases cannot
pass merely because the lock initially contains both member names.
It also reports missing and unexpected direct names. Supported:
explicit `[project.optional-dependencies]`, Poetry `[extras]`, simple
bare names, simple version-constraint declarations and local file
references. It does not validate the full PEP 508 grammar, versions,
resolved files, transitive dependencies, markers, nested extras, dynamic
extras or remote URL requirements; unsupported forms are unavailable.
Empty explicit extras omitted by a lock are reported as a roster
difference, not necessarily a packaging defect. Exit 0 matches the
selected roster, 1 differs, 2 unavailable or invalid. Both files
remain unchanged; no dependency resolution or install is triggered.

Native replay (optional: install the specified Poetry version into
a disposable environment): `python -B poetry_extra_roster_native.py`.
The two committed captures contain only invented names, not local paths.

[Poetry 2.4.3](poetry-extra-243-observed.json) ·
[Poetry 2.5.4](poetry-extra-254-observed.json).
