# Installed wheel is not necessarily the imported module

A real offline pip installation of one original pure-Python fixture
wheel succeeds. The isolated Python subprocess then uses explicitly
ordered roots: project folder first, target installation second.
With identical source bytes in a project-level shadow module the
runtime output is unchanged, but the imported path is different.
With different bytes the value changes. A namespace-only directory
does not override the later regular package. See
[observations](import-origin-observed.json).

Review an independently approved top-level source binding without
executing package code:

```sh
python -S -B -m packreceipt import-origin-review contract.json --require-contract-sha256 HEX --root ./project --root ./installed
```

Example contract fields: `{"module":"receipt_import_fixture","root_index":1,"path":"receipt_import_fixture/__init__.py","sha256":"APPROVED_FILE_SHA256"}`.
Root indexes are zero-based and order matters. The approved file digest
and contract digest must be retained independently. The checker uses
a private standard-library FileFinder with native suffix precedence
and checks the selected regular source path, root index and SHA-256;
it never imports the module. Missing binding or a different source
returns 1; malformed contracts, linked roots/selected paths, native
extensions and sourceless bindings are unavailable (2).
Exit 0 is only a match within these explicitly specified roots.

Trusted, settled ordinary directories only. This does not reconstruct
actual sys.path, meta-path hooks, zip imports, .pth startup code, package
submodules, namespace package imports, runtime plugins or code safety.
The synthetic runtime test executes only its own invented source.
It is not a sandbox or a guarantee of application behavior.

```sh
python -B -m examples.import_origin_replay
python -S -B -m unittest discover -s tests -p test_import_origin_review.py
```

## Compile the contract from an independently pinned wheel

No hand-computed member hash is required:

```sh
python -S -B -m packreceipt wheel-import-contract approved.whl --require-approved-sha256 APPROVED_WHEEL_SHA256 --module example --root-index 1 --out contract.json
```

The output is exclusively created (never overwrites an existing file).
It includes the independently approved wheel SHA-256 and exact selected
member digest; retain the printed contract SHA-256 for the subsequent
review. The compiler verifies the whole pinned archive, RECORD coverage
and matching declared purelib platform-independent tags. It only accepts
one direct top-level `.py` or package `__init__.py` source member and
refuses remapped purelib/platlib members, ambiguous choices, bad hashes,
and unsupported wheel layouts. It does not install or run the wheel,
and does not qualify the *actual* import until the explicit-root review.

Two published PyPI wheels — [idna 3.10](https://pypi.org/project/idna/3.10/)
and [six 1.17.0](https://pypi.org/project/six/1.17.0/) — were retrieved
using their [pinned artifact hashes](public-import-wheel-pins.json),
installed by offline pip into separate temporary folders without
importing either. Both approved compiled contracts matched the installed
source; copying identical bytes to an earlier project-level module did
not match. Neither package is defective: the test changes explicit path
order. [Recorded results](public-import-wheel-observed.json).

Use trusted exact wheel artifacts in a local wheelhouse to repeat:
```sh
python -B -m examples.public_import_contract_replay ./wheelhouse
```

## Try without pip or any package installation

From this development source tree, Python 3.10+:

```sh
python -S -B -m examples.try_import_origin
```

The command builds a tiny fictional wheel and a separate simulated
installation directory from original fixture bytes. The payload would
raise immediately if imported; neither the wheel nor its source is
installed or executed. It calls the actual PackReceipt development CLI
nine times: wrong wheel pin, approved compilation, refused overwrite,
approved binding, identical-byte shadow, different-byte shadow,
namespace-only prefix, wrong contract pin, and missing binding.
Expected return codes: `2,0,2,0,1,1,0,2,1`.
[Independent expected trial output](try-import-origin-observed.json).
All fixtures and outputs are temporary; the wheel and compiled
contract hashes remain unchanged. This is a no-install scope demo,
not a substitute for the separate actual pip installation research.
