# Verify literal file-name transformations before accepting delivery

[rclone #10858](https://github.com/rclone/rclone/issues/10858)
reports rejection of an equals sign in transformation values.
This study uses the actual checksum-matched Linux rclone 1.76.1
binary and only local disposable invented files, no remote or
production synchronization.

Twelve copies with three small distinct source files each
were evaluated against explicit literal prefix/suffix rules.
Six succeed with exact names and content. Five rules containing
additional equals signs return an error but still leave three
untransformed files in the destination. One prefix ending in
a space returns success while dropping that space. The latter
is a mismatch with our explicitly literal policy, not a claim
that all rclone whitespace semantics are incorrect.
Source SHA-256 rosters remain unchanged.

Review your existing trusted local flat folders without copying,
renaming or deleting anything:

```sh
python -S -B -m examples.literal_name_delivery original delivered \
  --rule 'prefix=a=b' --rule 'suffix=-v2'
```

Accepts only literal prefix/suffix rules, splitting on the first
equals sign and retaining all later characters. It compares
case-sensitive basenames and SHA-256 payloads; exit 0 exact,
1 missing/unexpected/wrong bytes, 2 unavailable. Flat regular
files only, no links, directories, shell commands or pattern
execution. Up to 256 files / 64 MiB in each folder.
It does not retry or repair a copy, and does not claim Windows,
cloud-provider or filesystem normalization equivalence.

[Native evidence](literal-name-observed.json). Replay:
`python -S -B -m examples.literal_name_native /path/to/rclone`.

Current development source, local portable zipapp and installed
wheel expose the same read-only command:

```sh
python -m packreceipt literal-name-review original delivered --rule 'prefix=a=b'
```

The example module remains compatible. The command is not part
of the previously published v0.1.0 release.

[Source/portable/installed command comparison](literal-name-cli-observed.json):
four cases and 12 actual CLI invocations agree (correct, altered
payload, missing member, invalid rule), with both folders unchanged.
