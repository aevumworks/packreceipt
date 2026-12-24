# Exact bytes versus declared text line-ending equivalence

For two explicitly selected UTF-8 files, use:

```sh
python -m examples.line_ending_review original.txt received.txt
```

The checker reports exact byte equality and equality after replacing CRLF
with LF in both byte strings. It rejects invalid UTF-8 and NUL-containing
files. It does not strip a BOM, add a final newline, replace lone carriage
returns, ignore other whitespace, parse a language, or rewrite files.
Use it only when the delivery contract explicitly permits line-ending
conversion for that text file. Exit 0 means equality under that narrow
normalization, 1 means a different result and 2 means invalid input.
It is never a substitute for a required exact-byte receipt, and matching
after normalization is not proof of equal runtime behavior.

## Actual Git checkout test

[Gemini API CLI issue #300](https://github.com/google-gemini/gemini-api-cli/issues/300)
already reports a copyright-header test that assumes LF. Independently
checking the official repository at
[revision f1c3b2b](https://github.com/google-gemini/gemini-api-cli/tree/f1c3b2bef1bf74226010de47ded9566ab2f833ba)
with actual Git checkouts under Linux, scoped to the 17 direct Go files
in the reported package, gave:

| Comparison | Count |
| --- | ---: |
| Different exact bytes between LF and CRLF checkouts | 17/17 |
| Equal after CRLF to LF normalization | 17/17 |
| Existing LF header prefix matched in original checkout | 17/17 |
| Existing LF header prefix matched in CRLF checkout | 0/17 |

Both checkouts had the same Git commit. The checkout settings were local
to disposable clones; no upstream code, tests or scripts were run, and
no developer's configuration was changed. This evidence checks the
specific header predicate, not the full upstream test or Windows runtime.
The report already has a proposed fix, so no duplicate issue was created.
