# A valid wheel can collapse two archive members into one installed path

The [PyPA wheel format](https://packaging.python.org/en/latest/specifications/binary-distribution-format/) separates archive unpacking from destination spreading. The archive root is installed under purelib or platlib; the matching .data subtree can supply files to either destination. Those two libraries often share one directory.

With native pip 26.3 (CPython 3.12, Linux), five fictional wheels have perfect independent RECORD verification and matching tags. All five install into fresh disposable targets with exit 0. Four collapse two archive file inputs to one installed path; the distinct control keeps both. Even identical bytes are not a distinct delivery of two inputs. These are synthetic boundary fixtures, not claims about popular package releases.

```sh
python -S -B -m packreceipt wheel-review received.whl --require-coinstalled-libs
python -B -m examples.wheel_spread_replay
```

The optional read-only policy maps exact case-sensitive regular-file paths under
the archive root and the matching .data/purelib and .data/platlib subtrees
to a common logical library directory. It reports duplicate destinations and
file/descendant conflicts without extracting or installing the wheel. RECORD
must pass independently. Non-library data, scripts and headers are counted but
excluded; unknown scheme or foreign spread prefix is refused. Specify this
policy only for a coinstalled purelib/platlib target. It does not prove full
installation integrity: existing environment files, script entrypoint
generation, case folding, normalization, symlinks, and distinct or nested
scheme directories are outside this exact projection. It does not predict
which input wins at a collision or execute candidate source. On exit 1
inspect the listed sources; 2 indicates unavailable evidence.

[Recorded native outcomes](wheel-spread-observed.json). The replay uses local
generated harmless wheels, no package index, and no candidate imports.
