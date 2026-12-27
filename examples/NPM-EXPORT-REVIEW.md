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
python -B -m examples.npm_export_review package.tgz approved-exports.json
python -m unittest discover -s tests -p test_npm_export_review.py -v
```

The JSON contract is an object with `package` (package name) and `targets` (list of objects with `subpath`, `mode`, `path`, `sha256`). For example, for an independently approved CommonJS entry, use subpath `"."`, mode `"require"`, relative file path `"cjs.cjs"`, and its exact lowercase SHA-256 from the approved staging source. A subpath such as `"./feature"` can be separately approved. Do not derive approvals from the received archive.

Exit 0 means selected explicit targets, file presence and approved SHA-256 values match; 1 means mismatch; 2 means evidence unavailable. The tool reads a bounded trusted `package/` tar.gz, refuses ambiguous members, and never extracts or executes package code. No dependency is needed. Scope: ordinary exact local export targets, explicit subpaths, ordered nested `node`, `import`, `require` and `default` conditions, and exact ASCII paths. Arrays, wildcards, custom and other conditions (including module-sync and types), percent encoding, legacy main lookup, ambiguous case-folded file names, and nonordinary TAR entries are outside the subset. Selected targets must be ordinary files, not directories.

The receipt is not a full Node resolver, transitive dependency or runtime test, package security audit, provenance proof, or guarantee for all Node versions/flags/platforms. Use trusted small settled artifacts only. Native CI checks the four original packages on Linux Node 24, with no network dependency or execution of downloaded package code.
