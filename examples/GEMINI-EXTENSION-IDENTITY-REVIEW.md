# A scaffold directory is not its extension identity

[Gemini CLI #31135](https://github.com/google-gemini/gemini-cli/issues/31135)
reports that ordinary scaffolding can create a manifest name which its
name validator rejects. We independently calibrated both scaffold
branches against the native validator at revision
`65067659da4db7a7f354379b7aa118b3cf2b749a` with Node 24.24.0.

18 actual handler calls created disposable directories. The handler's
success/exit helper was reached in all 18. Of nine names without a
template, four pass the native name validation and five (underscore,
dot, space, Chinese, plus) fail. With a manifest-only fixture copied
from the official custom-commands template, all nine names pass the
validator because the manifest name is always `custom-commands`, not
the directory basename. The nine success cases are *not* evidence of
nine unique installable extension names.

The replay calls the actual pinned handler, extracting its exact
standalone validator. Only logging and process exit are stubbed; only
the official template's manifest is copied into the test template.
It does not invoke the full CLI, link, install, run extensions or access
a model. No claim of upstream repair, full admission or security.

## Check a declared roster of independent extension packages

```json
[
  {"directory":"my_ext","name":"alpha","version":"1.0.0"},
  {"directory":"my.other","name":"beta","version":"1.0.0"}
]
```

One relative directory per independently approved name and version.
For settled, trusted local files:

```sh
python -B -m examples.gemini_extension_identity_review portfolio approved.json
```

Valid names use ASCII letters, digits, and dash (with a bounded input
length); versions are compared as exact strings, not validated for
SemVer or compatibility. The receipt flags missing, invalid or changed
identity and duplicate **exact, case-sensitive** manifest names among
the declared packages. It does not require the directory and manifest
name to match, discover other packages, inspect all manifest fields,
resolve names on a specific filesystem, or certify installation. It
never invokes or changes extension code. Exit 0 = match; 1 = discrepancy;
2 = unavailable or malformed contract/input.

```sh
python -m unittest discover -s tests -p test_gemini_extension_identity_review.py -v
```

## Replay the native source experiment

Download these three exact public files from the pinned commit,
without installing the Gemini CLI:

- [Scaffold handler](https://github.com/google-gemini/gemini-cli/blob/65067659da4db7a7f354379b7aa118b3cf2b749a/packages/cli/src/commands/extensions/new.ts)
- [Extension manager](https://github.com/google-gemini/gemini-cli/blob/65067659da4db7a7f354379b7aa118b3cf2b749a/packages/cli/src/config/extension-manager.ts)
- [Template manifest](https://github.com/google-gemini/gemini-cli/blob/65067659da4db7a7f354379b7aa118b3cf2b749a/packages/cli/src/commands/extensions/examples/custom-commands/gemini-extension.json)

Save the raw files as `new.ts`, `extension-manager.ts`,
`template.json`. The local runner rejects mismatched SHA-256 pins
before executing the reviewed source in a disposable fixture.

```sh
python -B examples/gemini-extension-native/run.py new.ts extension-manager.ts template.json
```

The same actual 18 generated manifests were compared to an independent
roster of distinct names. Four matched, five had invalid names and all
nine template copies differed from their individually approved names;
the reviewer reported one group of nine duplicate identities. See
[observed native and receipt output](gemini-extension-native/observed.json).
The original report's author volunteered to fix scaffolding; this
independent receipt is not a competing upstream patch.
