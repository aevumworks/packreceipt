# A valid wheel and distinct installed files can still claim the same plugin

Plugin registries use an entry-point group and name, not a filesystem
path. A pair of separately valid wheels with disjoint installed library
files can claim the same entry-point identity. A consumer that selects
the first matching declaration can choose a different plugin when its
search order changes. Other consumers may deliberately load all matches;
the receipt does not assume a universal selection policy.

Three fictional distributions were built locally with setuptools/wheel,
installed by pip (`--no-index --no-deps`) in separate temporary targets,
and queried with the actual Python `importlib.metadata.distributions`
entry-point collector. Only the two tiny authored fixture functions
are loaded. The control declares the same name in a different group,
which is not a collision in the selected group.

| Selected wheel set/order | RECORD and library ownership | Observed selected group count | First fixture output | Approved roster |
| --- | --- | --- | --- | --- |
| Alpha + unrelated group | pass | 1 | ALPHA | match |
| Alpha + Beta | pass | 2 | ALPHA | ambiguous |
| Beta + Alpha | pass | 2 | BETA | ambiguous |

This is not an importlib or pip bug: first-match is the authored
consumer's choice. The portable `wheel-plugin-review` preflight does
not install, import or execute anything.

## Independently approve the selected wheel set and group

```json
{
  "group": "receipt_fixture.plugins",
  "wheels": {
    "receiptalpha-0.0.1-py3-none-any.whl": "APPROVED_SHA256"
  },
  "entries": {
    "lookup": {
      "wheel": "receiptalpha-0.0.1-py3-none-any.whl",
      "target": "receiptalpha:lookup"
    }
  }
}
```

Retain the SHA-256 of the independently approved contract bytes. Then
supply all and only the selected local wheels:

```sh
python -S -B -m packreceipt wheel-plugin-review approved.json receiptalpha-0.0.1-py3-none-any.whl \
  --require-contract-sha256 APPROVED_CONTRACT_SHA256
```

The same command is in freshly built development zipapp and wheel,
not the published v0.1.0. Exit 0 match, 1 differing/ambiguous
declarations (or mismatching RECORD), 2 unavailable (including wrong
wheel/contract pin or unsupported metadata). The receipt reads the
same exact pinned wheel bytes used for RECORD and group inspection.
Group and names are exact case-sensitive strings; it requires a unique
approved name per selected group, even if two wheels use the same
callable spelling. Empty approved entries explicitly require no
declarations in that group. It does not inspect other groups, extras,
console/GUI scripts, installed discovery order, dependencies,
callable behavior or trust. Use independent install/import tests as
needed.

```sh
python -B -m examples.wheel_plugin_group_replay
python -S -B -m unittest discover -s tests -p test_wheel_plugin_review.py -v
```

The first requires local pip/setuptools/wheel, no package index; second
is dependency-free. [Observed native fixture](wheel-plugin-group-observed.json).

## An exact plugin declaration can still load the wrong source

The selected group has only one entry point, its owning wheel is valid,
and the installed target is byte-correct. Yet a separately supplied
project root earlier in Python's search path can shadow the module
named by that entry point. Actual `EntryPoint.load()` resolves the
callable using ordinary import resolution; its metadata owner is not
a proof of the module's source location.

An authored wheel is built and installed offline. The only executed
fixture function returns a fixed string. All four scenarios retain the
same wheel, installed payload, distribution metadata and unique entry
point declaration. The independent source contract is compiled from
the same approved wheel with expected root index 1.

| Earlier root | Wheel roster | Installed target | Runtime output | Source root | Source binding |
| --- | --- | --- | --- | --- | --- |
| Empty | match | match | APPROVED | 1 | match |
| Identical source bytes | match | match | APPROVED | 0 | different |
| Different source bytes | match | match | OTHER | 0 | different |
| Namespace-only directory | match | match | APPROVED | 1 | match |

In the identical-shadow case, even a successful fixture output cannot
distinguish the wrong source. Combine the existing wheel-plugin-review,
wheel-target-review and [import-origin review](IMPORT-ORIGIN-REVIEW.md)
for this explicit ordinary-root, top-level pure-Python scope. None of
these checks executes installed code. They do not cover arbitrary
`sys.meta_path` hooks, already imported modules, remote plugins,
submodules or hostile code; the replay uses fresh isolated processes
with only authored fixture code.

```sh
python -B -m examples.wheel_plugin_import_replay
```

[Observed native controls](wheel-plugin-import-observed.json).
