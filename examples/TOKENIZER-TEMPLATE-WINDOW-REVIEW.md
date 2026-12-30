# Fixed single-sequence special-token window receipt

The v2 plan of the existing `tokenizer-capability-review` command can
explicitly declare fixed prefix and suffix special IDs. A total token
budget must reserve room for them. The independent plan checks both
ordered IDs and the special-token mask of every expected window.
Content IDs must be unique in this profile and disjoint from special IDs.
This is a synthetic, single-sequence profile, not a general model template
engine or pair-truncation validator. V1 plans are unchanged.

The native WordLevel fixture has two special IDs and twelve
distinct content positions and a total window budget of six (four content
positions, overlap two). For both directions:

| Observed route | Required windows & masks | Content coverage per direction |
|---|---|---|
| 0.22.2 configured | matched | 12/12 |
| 0.23.2 configured | different | 6/12 |
| 0.23.2 manual content then post-process | matched | 12/12 |
| 0.23.2 naive truncation after template | different | 12/12 |
| 1.0.1 configured (serialized fixture loaded) | unavailable | 4/12 |

The last route uses the native compiled tokenizer API. The leading IDs
are correct, but the special mask and overflow outputs are unavailable.
This does not imply incorrect IDs-only behavior. The naive route shows
why simply counting unique covered tokens is insufficient.

## Reproduce with no tokenizer dependency

```sh
python -S -B -m packreceipt tokenizer-capability-review examples/tokenizer-template-plan.json examples/tokenizer-template-0232-manual-capture.json --require-approved-sha256 dd8bdc3453f0852564b9cdedb26d041094c340a801d98bd5d7033f6ffc134551
```

Swap the capture file for another supplied route. Exit 0 matches; exit 1
means at least one required output differs or is unavailable; exit 2
refuses invalid or stale evidence. The plan pins the exact invented
input and full content-ID roster. No artifact is modified.

A separate native 324-case matrix uses the same two-special-token shape,
lengths 7/11/12, total budgets 6/7/8, strides 0/1/2 and both directions.
0.22.2 configured output matched all 54; 0.23.2 configured output matched
12/54 despite 54 correct leading windows. Both versions' naive manual
after-template truncation covered every position in all 54 cases but
matched zero complete rosters and masks. Correct content-first native
truncation followed by post-processing matched all 54 in both. This
does not establish general equivalence for other templates, normalization,
pair policies, repeated IDs or memory/performance.

Native replay with the corresponding package:
`python -B -m examples.tokenizer_template_capture configured` (or
`manual` / `naive` on the older bindings);
`python -B -m examples.tokenizer_template_matrix` (older bindings only).
