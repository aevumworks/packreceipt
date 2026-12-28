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
