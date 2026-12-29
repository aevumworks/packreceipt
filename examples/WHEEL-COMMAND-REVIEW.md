# Check whether an explicitly recommended command is declared by a wheel

[OpenAI Python #4566](https://github.com/openai/openai-python/issues/4566)
reports a diagnostic recommending an absent `openai migrate` command.
This is independent package-acceptance research, not another upstream
issue or a request to install an older SDK.

The four actual public universal OpenAI wheels below were fetched from
PyPI and verified against their published SHA-256. The complete unsigned
RECORD is verified. An independent Python importlib.metadata reader agrees
with the console-script declaration; archive membership independently
checks the source-module launcher.

| SDK | Literal migration advice in old API source | openai console declaration | openai/__main__.py |
| --- | --- | --- | --- |
| 1.0.0 | not found in inspected old API path | present | present |
| 2.0.0 | found | present | present |
| 3.0.0 | found | absent | absent |
| 3.76.1 | found | absent | absent |

Presence of a launcher does not establish that any particular subcommand
works. Absence in one wheel does not prove that a separate installed
distribution or executable cannot supply that command. The receipt
does not run the SDK, migrate files, inspect the user's environment, or
claim anything about API availability.

```sh
python -m packreceipt wheel-command-review package.whl --kind console \
  --name openai --require-wheel-sha256 APPROVED_SHA256
python -m packreceipt wheel-command-review package.whl --kind python-module \
  --name openai --require-wheel-sha256 APPROVED_SHA256
```

For console names, the receipt recognizes ordinary declared entry points
and direct .data/scripts members, refuses collisions/case aliases, and
does not accept a GUI-only binding as a console launcher. For Python
modules it recognizes bounded source .py and package __main__.py
candidates in the wheel's direct and ordinary library-spread paths.
It deliberately does not prove import success, executable permissions,
PATH resolution, dependencies, or actual subcommand behavior.

Use independently known hashes in
[public wheel pins](public-wheel-command-pins.json), download each
listed wheel into a local wheelhouse, then run:

```sh
python -B -m examples.public_wheel_command_replay wheelhouse
```

[Recorded observations](public-wheel-command-observed.json).
