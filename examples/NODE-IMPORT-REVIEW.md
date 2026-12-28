# Installed Node module origin review

The [CueTax compaction clean-install failure](https://github.com/aevumworks/cuetax/tree/8f3ff2fda412ee55f4c793d2830d2e68f33488d0/pilots/session-compaction)
was masked locally by an ancestor dependency. Packages can also select a
different existing file for ESM vs CommonJS. Check the selected native
resolver path and bytes against an independently approved binding instead of
executing the dependency. The standalone source utility requires Node 24,
and no npm install:

```sh
node --experimental-import-meta-resolve examples/node_import_review.mjs /absolute/approved-root approved.json
```

Contract example (replace the SHA with your independently approved digest):
```json
{"caller":"src/caller.mjs","specifier":"fixture-dep","mode":"import","target":"node_modules/fixture-dep/esm.mjs","sha256":"667a08c46b57a3adf8a792edaa696fbc29ec7544c33dd3cc1662e64c70c25a88"}
```
Exit 0 exact, 1 mismatch/unresolved, 2 invalid/unavailable. The two modes
are native default ESM import and CommonJS require, not custom loaders,
bundler resolution, custom conditions or execution of selected modules. The
resolver may consult ancestor package metadata but the receipt never reads
selected source bytes outside the explicit root. Use only a settled,
authorized layout; no race protection or sandbox guarantee. The utility
is in the source bundle, not the Python wheel/zipapp CLI.

```sh
node examples/node_import_replay.mjs
```
Eight fictional resolver controls use fresh Node processes (module resolver
caches can otherwise preserve old paths). Both in-root branches pass; wrong
condition, wrong bytes, same/different bytes in an ancestor, unresolved
dependency and nonexistent exported target fail. Every synthetic selected
module throws if executed; the receipt never imports it.

The optional real-package replay reads a pinned fully installed CueTax
fixture (run its documented npm ci with optional dependencies included):
```sh
node examples/node_import_sdk_replay.mjs /path/to/cuetax/pilots/session-compaction
```
Actual installed Agents 0.18.0 Node shim resolves the approved MCP 2.6.0
source; moving that same selection into an ancestor in a copied resolver
fixture fails as outside_root, and removing it fails as unresolved.
The original installation is not modified by this replay. This establishes
one selected binding, not all transitive dependencies or runtime behavior.
