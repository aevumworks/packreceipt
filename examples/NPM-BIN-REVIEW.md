# npm installed executable identity, not just successful install

[npm issue #9868](https://github.com/npm/cli/issues/9868) reports a
direct dependency's executable shadowed by a transitive dependency.
An independent fixture with entirely local synthetic packages reproduced
the analogous collision under Node 24.24.0, npm 11.21.3 on Linux.
Both `npm pack` and offline `npm install` succeeded. With direct package
`a-direct`, `node_modules/.bin/check-bin` invoked the direct script.
Renaming that package to `z-direct` (same direct script content) selected
the transitive `b-old` script; explicit invocation of the direct target
still returned DIRECT. No real third-party package was installed or
executed. The fixture disables package lifecycle scripts and network use.

The POSIX-only read-only `npm-bin-review` requires a separately approved
direct dependency key, explicit installed package `bin` map target,
exact canonical relative `.bin` symlink spelling, and target SHA-256.
It verifies the approved target is an ordinary file under the named
installed package; it does not follow or execute unexpected link
targets. It is deliberately conservative (Windows shims, alternate
link spellings, aliased physical locations or nonordinary files are
outside the verified subset). Trusted settled local trees only; this
is not an executable safety scan or proof that scripts behave as desired.

```json
{"package":"z-direct","bin":"check-bin","path":"cli.js","sha256":"<approved-source-file-sha256>"}
```

```sh
python -B -m packreceipt npm-bin-review /path/to/installed/project approved.json --require-contract-sha256 <approved-contract-sha256>
python -B -m examples.npm_bin_replay
```

Exit 0 means selected link and binding match, 1 means observed mismatch,
2 means unavailable/unsupported evidence. The native fixture additionally
executes only its authored diagnostic code to check the physical link
acceptance. No upstream issue or PR is duplicated.

Local delivery check: built the inspected wheel and portable zipapp from
this source; the two native installed trees produced byte-identical
review JSON and exit codes 0/1 across source, zipapp, and installed CLI
(six invocations). No release upload was performed.
