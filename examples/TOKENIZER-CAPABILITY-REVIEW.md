# Tokenizer workflow capabilities are separate from ID identity

A tokenizer delivery that passes an IDs-only replay can still be
incompatible with source citations or long-document windows. This
synthetic WordLevel/WhitespaceSplit experiment uses eight two-input
Unicode pairs and twelve distinct, invented word IDs. No model or
weights are downloaded.

The [0.23.1 overflow behavior report](https://github.com/huggingface/tokenizers/issues/2091)
and [v1 overflow roadmap issue](https://github.com/huggingface/tokenizers/issues/2523)
already describe the relevant changes. The v1 missing APIs are documented
capability gaps, not new defects.

| Native Python binding | Pair IDs | Selected source owner & codepoint span | Configured 4-token/stride-2 window |
| --- | --- | --- | --- |
| 0.22.2 | 8/8 | 8/8 | 5 windows, 12/12 positions |
| 0.23.2 | 8/8 | 8/8 | 1 window, 4/12 positions |
| 1.0.1 | 8/8 | unavailable | leading window matches, overflow unavailable |

The 324-case native window matrix varies length (7,11,12), budget (4,5,6),
stride (0,1,2), left/right direction, and configured/manual truncation.
0.22.2 matched all 108 expected rosters. 0.23.2 configured truncation
returned correct leading arrays but incomplete coverage in 54/54 cases;
manual full-encoding `Encoding.truncate` produced the expected arrays in
54/54 cases. 1.0.1's configured leading arrays matched in 54/54 cases, but
stride/overflow and manual-window outputs were unavailable. This is a
no-special-token fixture, not a general claim that manual truncation is
equivalent for real model templates, pairs or performance.

## Run the fixed capability receipt without a tokenizer

Replace the capture file with the desired version (0222, 0232, 101).

```sh
python -S -B -m packreceipt tokenizer-capability-review examples/tokenizer-capability-plan.json examples/tokenizer-capability-0222-capture.json --require-approved-sha256 4a07553b6e9fd258ad784702500038cf179fae154f4b177cba4836b11436da75
```

The plan separately pins the Unicode input identities, ordered IDs, one
source owner/index/span per pair, and the full unique-ID no-template
window contract. The opaque source digests and exact token index prevent
matching the same visible E from the wrong input. Coordinates are Unicode
codepoints, not bytes or UTF-16; display adapters must convert them.
The report independently compares ordered windows and coverage; identical
coverage alone is not parity. Missing native output is `unavailable`,
not an empty successful array.

Exit 0 matches all required outputs, 1 differs or is unavailable, and
2 rejects stale or malformed evidence. This is a bounded synthetic
capability test and does not prove that a capture is authentic, that any
arbitrary tokenizer is semantically correct, or that a production model
can be migrated. No files are changed.

Native replay requires the selected Tokenizers release:

```sh
python -B -m examples.tokenizer_capability_capture
python -B -m examples.tokenizer_window_matrix
```

A receipt can be interpreted by comparing the captured version and chosen
route independently. Keep the existing tokenizer-roundtrip ID verdict
separate; an IDs-only consumer need not require these additional outputs.

Source, portable zipapp and installed development wheel parity can also be
replayed with `python -B -m examples.tokenizer_capability_cli_replay`.

For fixed prefix/suffix special-token masks and total-length budgets, see the
[separate v2 profile](TOKENIZER-TEMPLATE-WINDOW-REVIEW.md). The original v1
plan and captures retain their exact semantics.
