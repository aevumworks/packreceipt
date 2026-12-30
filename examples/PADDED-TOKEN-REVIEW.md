# The same active token sequence does not establish the same padded batch

Two inference input batches can share the exact model, tokenizer, row lengths and active sequences but differ in where padding sits. Separately, a mismatched attention mask can select different tokens despite byte-identical token IDs and equal active counts.

This local experiment uses the public Qwen3-0.6B tokenizer revision c1899de289a04d12100db370d81485cdf75e47ca and Transformers 4.57.1. Only three pinned tokenizer/configuration artifacts are downloaded; no model weights, tensor runtime, model execution, GPU, or provider calls. Three fictional prompts produce lengths 17, 27, 38. Native left/right padding both preserve the independently tokenized active sequences, but right padding leaves the final array position inactive for the short rows. Pairing the left-padded IDs with right-padded masks changes the selected active sequences for those two rows despite identical raw IDs and active counts. Reordering rows is also a mismatch.

```sh
python -S -B -m packreceipt padded-token-review examples/padded-token-approved.json examples/padded-token-wrong-mask.json --require-approved-sha256 ae3b2d54dafcf91747ad002449bcfd7ba09fb208c4a9a28ba690828c6bcb8718
```

Expected exit 1, not an inference failure: the approved receipt describes left padding, and the candidate describes the intentionally wrong masks. Exact self-control returns 0; a malformed or unpinned receipt exits 2.

Generate selected row receipts with `packreceipt.padded_token_review.observe(rows)`: each explicit row contains a case ID, integer `input_ids` and binary integer `attention_mask`. The summary retains exact ordered IDs/mask/active-token hashes, lengths, and whether the last tensor position is active. It requires fixed rectangular batches with at least one active token per row, unique IDs and bounded inputs. This does not prescribe a universal padding side, infer position IDs, establish prompt semantics, certify a backend's generation behavior or replace model-specific mask handling. It compares externally captured declarations and observations; hashes do not establish provenance or authorization.

[Observed native replay](public-padded-token-observed.json) · `python -B -m examples.public_padded_token_replay tokenizer-only/qwen3-original` (see [pinned tokenizer setup](PROMPT-CONTRACT-REPLAY.md)).

## Token ID equality is not an attention-mask rule

A second native Qwen3 control adds literal occurrences of the tokenizer's pad special token to fictional input text (one and two occurrences, plus an ordinary control). The actual tokenizer emits token ID 151643 both inside an active prompt and at inserted padding positions. It sets mask 1 at the former and mask 0 at the latter.

A downstream reconstruction using `int(token_id != pad_token_id)` leaves every ID unchanged but loses one/two active tokens in the affected rows, in both left and right padding. The unchanged ordinary row loses none. Six row/padding controls establish this specific tokenizer behavior; no model runs and no claim about a particular generation backend.

The native replay now records independent approved vs ID-derived mask receipts for both sides. The same source, generated zipapp, and installed wheel also execute six synthetic receipt controls each (18 CLI calls with identical output and exit codes). Those tests reuse the already-built artifacts used by the existing chat-token delivery regression. Inputs stay unchanged. The package checks an observed mask rather than inferring it from a special-token ID.

## Bounded capture allocation for long rows

For validated integer arrays the capture now updates the canonical JSON
SHA-256 preimages in chunks of at most 4,096 positions. Empty active-token
chunks introduce no commas; the complete token, mask and active-token hashes
are unchanged. A synthetic 100,000-position row (`ids[i]=13*i`,
`mask[i]=int(i%3!=0)`) produced the same complete report before and after
the change. Python 3.12 tracemalloc additional peak allocation declined
from 1,992,022 to 154,984 bytes (92.2%). The input arrays and parsed
capture still occupy memory; this does not claim streaming JSON ingestion,
inference savings or a speedup. Twenty-eight independent canonical JSON
digest comparisons cover exact chunk boundaries, all-active rows and
long empty active chunks.

## Capture and review your own explicit arrays from the command line

The capture command reads a bounded JSON file with schema `packreceipt.padded-token-capture.v1` and an explicit ordered `rows` array; each row contains `id`, `input_ids`, and `attention_mask`. It prints the existing hash-only receipt schema, without emitting token or mask arrays, editing inputs, downloading data or constructing masks from token IDs. If supplied, `--require-input-sha256` must match the exact captured input file bytes. A read-only capture is not approval; an independent reviewer retains the approved receipt hash before inspecting a candidate.

```sh
python -S -B -m packreceipt padded-token-capture examples/padded-token-capture-example.json > approved.json
python -S -B -m packreceipt padded-token-capture examples/padded-token-capture-wrong-mask.json > received.json
python -S -B -m packreceipt padded-token-review approved.json received.json --require-approved-sha256 APPROVED_SHA256
```

Replace `APPROVED_SHA256` with the independently retained exact byte hash (the demonstration's LF output hash is `8c8c40ea5a967c90972aaf6681feb0f92881cd0207950e27dc6557c0e0bdbdd4`; different terminal newline rendering may produce a different byte hash). The fixture's identical ID arrays have different first-row active count/mask/active hash/terminal-active verdicts. Captures return 0 for valid explicit rows, 2 for invalid or mismatched pin. The reviewer also refuses an internally contradictory fully-active summary (all positions active requires terminal-active and equal full/active token hashes). It does not establish that the capture came from an actual model.

Four capture controls × source, zipapp and installed wheel = twelve identical CLI output/exit verdicts, in addition to the eighteen review controls. Neither runtime installation nor model use is required by the capture/review commands themselves.

## Overflow windows must retain the original source identity

An embedding/RAG batch may split one source into multiple overlapping token
windows. The batch's ordered token and offset arrays alone do not identify
which source owns those windows: two separate records may contain identical
text. Actual Qwen3-0.6B tokenizer, Transformers 4.57.1 and Tokenizers 0.22.2;
the same three pinned tokenizer/config files as above. No model weights,
provider calls or inference. Three invented documents, first two with
identical text, max length 12, stride 4, produce 4 + 4 + 2 windows.

The native batched `overflow_to_sample_mapping` matches the independently
tokenized per-document baseline exactly. A deliberately swapped source mapping
for the two identical documents changes eight owners while retaining every
ordered token ID and offset. Dropping stride and changing offsets are
separate detected controls; these are constructed downstream changes, not
a claim the tokenizer itself reordered the data.

```sh
python -B -m examples.public_overflow_window_replay tokenizer-only/qwen3-original
python -S -B -m packreceipt overflow-window-review approved.json delivered.json --require-approved-sha256 APPROVED_SHA256
```

The local review input is an ordered JSON array of explicit rows, for example
`{"source_id":"doc-a","window":0,"input_ids":[1,2],"offset_mapping":[[0,1],[2,3]]}`.
Window ordinals start at zero for each source. Compare an independently
approved capture against the observed candidate and retain its exact byte
digest. The tool compares source identity, window ordinal, token counts,
token and offset digests, not raw contents. Unknown/duplicate JSON members,
invalid arrays or noncontiguous window ordinals fail closed. It does not
assume a universal stride, validate original text from offsets, infer
a source ID from equal text, or establish the quality of retrieval.
Exit 0 matches, 1 differs, 2 unavailable. The review command is part of the development source, generated zipapp
and installed wheel. Fifteen source/portable/installed controls
compare equal outputs and exit statuses. No published release changed.
Native replay is required in tokenizer CI.
