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
