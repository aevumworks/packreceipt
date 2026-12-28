# npm pack/install success does not establish approved export bindings

The [npm pack documentation](https://docs.npmjs.com/cli/pack/) and [package files rules](https://docs.npmjs.com/files/package.json/) govern published contents. [Node's package documentation](https://nodejs.org/api/packages.html#conditional-exports) defines explicit exports and condition order. This experiment checks the relationship between actual packed files and separately approved import/require targets, rather than assuming a successful installation verifies the public interface.

Native npm 11.21.3 and Node v24.24.0 on Linux packed four original, dependency-free, fictional packages with lifecycle scripts disabled. Each tarball was installed into a separate temporary consumer, offline, with scripts disabled. Only the tiny invented modules were actually loaded.

| Fixture | Pack / install | ESM root | CommonJS root | ESM feature | Independent receipt |
| --- | --- | --- | --- | --- | --- |
| Approved | 0 / 0 | esm.mjs | cjs.cjs | feature.mjs | match |
| CJS excluded from files | 0 / 0 | esm.mjs | MODULE_NOT_FOUND | feature.mjs | missing target |
| Default condition before require | 0 / 0 | esm.mjs | esm.mjs | feature.mjs | wrong target |
| Feature points at other included file | 0 / 0 | esm.mjs | cjs.cjs | alternate.mjs | wrong target |

The three failures are package authoring/release errors, not claims of an npm or Node defect. In the order case, Node 24 can load the simple ESM module through require; success still fails the independent CommonJS target contract. All 12 native loads agree with the independent static receipt on the selected/present paths in this bounded experiment.

## Verify a local tarball against a separately approved contract

```sh
python -B -m packreceipt npm-export-review package.tgz approved-exports.json
# optional: add --require-contract-sha256 <independently-approved-sha256>
python -m unittest discover -s tests -p test_npm_export_review.py -v
```

The JSON contract is an object with `package` (package name) and `targets` (list of objects with `subpath`, `mode`, `path`, `sha256`). For example, for an independently approved CommonJS entry, use subpath `"."`, mode `"require"`, relative file path `"cjs.cjs"`, and its exact lowercase SHA-256 from the approved staging source. A subpath such as `"./feature"` can be separately approved. Do not derive approvals from the received archive.

Exit 0 means selected explicit targets, file presence and approved SHA-256 values match; 1 means mismatch; 2 means evidence unavailable. The same command is included in locally built portable zipapps and installed wheels. The optional independent contract pin prevents a changed approval file from silently replacing the reference; both exact contract and artifact SHA-256 values are reported. 18 actual source/zipapp/installed invocations agree across approved, wrong binding, missing target, wrong target bytes, invalid archive and wrong approval pin cases. The tool reads a bounded trusted `package/` tar.gz, refuses ambiguous members, and never extracts or executes package code. No dependency is needed. Scope: ordinary exact local export targets, explicit subpaths, ordered nested `node`, `import`, `require` and `default` conditions; known `types` branches are inactive under ordinary Node 24 resolution (no custom conditions or TypeScript checks), and exact ASCII paths. Arrays, wildcards, custom and other conditions (including module-sync; browser requires the explicit opt-in below), percent encoding, legacy main lookup, ambiguous case-folded file names, and nonordinary TAR entries are outside the subset. Selected targets must be ordinary files, not directories.

The receipt is not a full Node resolver, transitive dependency or runtime test, package security audit, provenance proof, or guarantee for all Node versions/flags/platforms. Use trusted small settled artifacts only. Native CI checks the four original packages on Linux Node 24, with no network dependency or execution of downloaded package code.

## Calibration against four actual public packages (no package execution)

Four exact npm registry tarballs totaled 15,202 bytes: yocto-queue 1.2.1, p-limit 6.2.0, strip-ansi 7.1.0 and kleur 4.1.5. The [independent contracts](npm-public-contracts.json) pin the public registry SHA-512 integrity and the Git source commit reported for each release. The selected module bytes were fetched independently from those commits and checked against their Git blob IDs; all five distinct module files match the packed contents. Eight selected import/require/subpath targets agree with actual Node 24 resolution. Kleur's generated CommonJS targets are not independently approved in this study, so only its two ESM exports are checked. A require path resolution is not evidence that the module can actually execute.

Native Node `import.meta.resolve` and `require.resolve` run against a temporary metadata-only tree: the relevant package.json fields plus empty ordinary file placeholders. This checks resolution without loading any third-party package code or installing its dependencies. The archives are never executed, modified, or bundled here.

Fetch these four exact artifacts into an empty directory with `npm pack <name>@<version> --ignore-scripts`, or download the pinned registry URLs in the contract file. Then run from the extracted PackReceipt source root:

```sh
python -B -m examples.npm_public_replay path/to/downloads
```

The replay verifies the SHA-512 pins and compares the exact observations in [npm-public-observed.json](npm-public-observed.json). This calibrates the explicit Node target receipt, not complete package acceptance or TypeScript type resolution. The tool accepts the common `types` branch as inactive in ordinary Node 24 resolution, while continuing to reject unsupported custom conditions and patterns.

## Browser bundler versus Node: explicit opt-in

With actual esbuild 0.25.12 (browser platform, explicit empty custom conditions, empty main fields and extension fallbacks), Node 24 and npm 11.21.3, three independently authored fictional tarballs all pack/install and resolve the intended server module in Node. Yet the browser bundle can select the wrong existing target or fail entirely.

| Fixture | Node import | esbuild browser metafile | Receipt |
|---|---|---|---|
| Browser first | server.mjs | client.mjs | match |
| Default before browser | server.mjs | server.mjs | wrong target |
| Browser target excluded | server.mjs | build fails | missing target |

Add a target with `"mode":"browser-import"` and the independently approved browser module path and SHA-256. Ordinary Node targets may be included in the same approval. This opt-in activates the bounded ordered conditions `browser`, `import`, `default` (no custom/module conditions); ordinary Node selection remains separate. The native test compares esbuild's actual input metafile to the receipt, not an invented resolution result. Legacy top-level browser mapping is refused, as are wildcards, fallback arrays and other condition keys. The tool does not implement generic bundler resolution, plugins, extension/index fallback, graph traversal, or prove runtime equivalence. It never bundles or executes inspected package code. A package can pass Node and fail the explicitly approved browser target.

```bash
root=$(mktemp -d)
npm install --prefix "$root" --ignore-scripts --no-audit --no-fund --no-save esbuild@0.25.12
PACKRECEIPT_ESBUILD_MODULE="$root/node_modules/esbuild" python -m unittest discover -s tests -p test_npm_browser_export_review.py -v
```
