# A three-project research delivery check

File agreement alone does not establish reproducibility. This small,
no-install development trial combines a fixed research artifact roster
with **CueTax** notebook dependency/output receipts, **RankLineage**
distinct resampling block receipts, and **PackReceipt** byte delivery.

The source ZIP includes the exact pinned, unmodified MIT companion
files and their original license notices in [research_sources](research_sources/).
No separate downloads, install or network access are needed. For independent
source review, compare against
[CueTax notebook receipt](https://raw.githubusercontent.com/aevumworks/CueTax/195e7a2b4b8f23e904bd78710ba3089cdbd18b8c/pilots/notebook-output-provenance/notebook_receipt.py)
and [RankLineage resampling receipt](https://raw.githubusercontent.com/aevumworks/RankLineage/4d38d13aba90ab2802586ea71ce6914e808da8af/resample_block_receipt.py).
Both exact SHA-256 values are checked before their reviewed Python source
executes. No notebook code, model or external service is invoked.

```sh
python -S -B -m examples.research_delivery_trial
```

The [recorded trial](research-delivery-observed.json) exercises 12 actual
subprocess verdicts against invented local bundles: one passes, nine
reject mismatched or missing evidence, two reject incorrect pins.
Three deliberately incorrect bundles are frozen after the error:
PackReceipt agrees with the new bytes, but the independently preserved
notebook receipt, draw-block contract or required roster rejects them.
This is a negative control; it does **not** generate legitimate approval.

## Your own quiet-folder review

Keep a contract JSON outside the candidate directory containing:
`manifest` (trusted PackReceipt manifest), `notebook_plan`,
`notebook_receipts` (captured while cells actually execute, not
reconstructed after editing), and `draw_plan` (explicit worker roster,
draw count and context digest). The candidate convention in this pilot
is exactly `notebook.ipynb`, `samples.json` (the captured block
observations) and `result.json`. Retain the independently approved
contract byte SHA-256 before accepting the delivered files.

```sh
python -S -B -m examples.research_delivery_gate contract.json ./received --require-contract-sha256 APPROVED_SHA256
```

Exit 0: all five bounded gates match. Exit 1: missing or mismatching
evidence. Exit 2: unavailable/invalid evidence or source/contract pin
mismatch. The gate reports matching declared evidence, not statistical
validity, code safety, model quality, authenticity or correctness of a
score. Equal block hashes identify identical blocks, distinct hashes do
not establish independence. Undeclared notebook state and dependencies
remain outside scope. The example uses invented data, not any private
research files. It never uploads or modifies a candidate.

To supply separately downloaded copies instead of the bundled snapshots, use
`--cue-source PATH --rank-source PATH`. The same exact hash checks apply.

## Printable receipt

Append `--format html` to the same gate command and redirect stdout to a **new file outside the candidate directory**, for example `> review.html`. Open that file locally to see the five acceptance gates and notebook/worker evidence. JSON remains the default; both formats return the same exit code. The report contains only bounded verdict information, not cell source, output text or sample arrays. No external scripts, fonts or network resources.


## Optional sixth gate: result artifact bound to captured output

For an experiment whose declared output is a single JSON object, add
`"result_binding":{"cell_id":"result"}` to the independently approved
contract **before** pinning it. The named code cell must have exactly
one captured stdout stream containing one JSON object. The gate compares
that complete object to `result.json`, preserving JSON value types,
arbitrarily large integers, and exact Decimal numeric values. Integer
and decimal types are distinct; decimal lexical spellings with equal
values are not a byte-level check. Duplicate members, multiple outputs,
diagnostic text, or missing evidence are not guessed.

This closes a concrete gap: a wrong result file frozen into a new byte
manifest could pass the original five gates while notebook provenance
and draw receipts remain unchanged. The optional v2 report adds the
result-binding verdict as a sixth gate. Existing v1 contracts and JSON
reports are unchanged. The new gate verifies the declared binding, not
scientific correctness or trustworthiness of the captured output.

`python -S -B -m unittest discover -s tests -p test_research_result_binding.py`
checks exact typed values, ambiguous/missing outputs, and two real
local artifact assemblies where both byte comparisons match but the
wrong result fails v2. Optional native IPython 9.19.1 replay:
`python -B -m examples.research_result_binding_replay` captures invented
JSON stream output and checks 12 controls (four exact matches, eight
changed type/value or extra-key failures).
