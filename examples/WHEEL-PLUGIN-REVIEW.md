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
Group and names are exact case-sensitive strings. Plugin targets may be a
module or a module:object declaration; script launchers retain their own
stricter callable-only check. It requires a unique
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

## Calibration against real Pytest required_plugins

Actual Pytest 9.0.2 and Pluggy 1.6.0 exercise module-only entry points
in the `pytest11` group. The wheel roster now accepts an explicit
module-only target for plugin groups (not for script launchers).
Each isolated process runs one fictional test with
`required_plugins = receiptpytestplugin==0.0.1`. The selected plugin
writes its source-root and hook marker to a temporary trace, and the
successful test records the actual registered distribution.

| Invocation / explicit roots | Pytest exit | Required distribution accepted | Imported code / hook | Source binding |
| --- | --- | --- | --- | --- |
| Normal discovery | 0 | yes | APPROVED / APPROVED | match |
| Earlier differing module | 0 | yes | OTHER / OTHER | different |
| Disable autoload, `-p receipt-demo` | 0 | yes | APPROVED / APPROVED | match |
| Disable autoload, `-p receiptpytestplugin` | 4 | missing required plugin | APPROVED import, no configure hook | match |

The same pinned wheel roster and installed target pass in every case.
This is not a Pytest defect: the requirement checks the registered
declaring distribution and version, not executable source origin.
Conversely an explicitly imported module may be the intended source
without providing the required distribution registration. See
[Pytest's required-plugin check](https://github.com/pytest-dev/pytest/blob/9.0.2/src/_pytest/config/__init__.py#L1430-L1460)
and [Pluggy's entry-point loader](https://github.com/pytest-dev/pluggy/blob/1.6.0/src/pluggy/_manager.py#L392-L421).
The independent source contract does not replace the required-plugin
check, and the test does not recommend enabling arbitrary plugins.

```sh
python -m pip install --target /tmp/receipt-pytest-deps pytest==9.0.2 pluggy==1.6.0
python -B -m examples.pytest_plugin_binding_replay /tmp/receipt-pytest-deps
```

[Observed native run](pytest-plugin-binding-observed.json). No external
plugin is executed; the wheel is built and installed offline from
authored fixture source. The isolated process receives only the
explicit roots and pinned Pytest/Pluggy dependency target.
