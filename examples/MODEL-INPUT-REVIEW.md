# One preflight before a local model delivery

Check **two independent inputs** before spending accelerator time
on a model: actual Safetensors header ownership against an approved
index, and saved uv runtime module ownership against an approved
import roster. The contracts come from a single independently pinned
plan so two individually valid but unrelated approvals cannot be
substituted.

```json
{
  "schema": "model-input-review-v1",
  "index_sha256": "<approved index SHA-256>",
  "runtime_contract_sha256": "<approved runtime roster SHA-256>",
  "shards": ["a.safetensors", "b.safetensors"]
}
```

Pin this exact plan using a trusted SHA-256 recorded before reviewing
candidate files. Supply the complete actual shard roster, the original
approved index and runtime roster, and the saved environment metadata.
The independent checks are documented in [Safetensors index
receipt](SAFETENSORS-INDEX-REVIEW.md) and [uv runtime ownership
receipt](UV-RUNTIME-OWNERSHIP.md).

```sh
python -S -B -m packreceipt model-input-review plan.json \
  --require-plan-sha256 APPROVED_PLAN_SHA256 \
  --index model.safetensors.index.json \
  --shard a.safetensors --shard b.safetensors \
  --runtime-contract runtime.json --metadata uv-metadata.json
```

The same command is available in the development zipapp and wheel.
No model, weight payload, GPU, package import, network, or uv sync
operation is performed by the command. It reads only the supplied
local evidence. Exit 0 all covered evidence matches, 1 mismatched
evidence, 2 unverified or unavailable evidence. If one axis is
unavailable, the other still receives its own verdict. The aggregate
is not a launch authorization, full model integrity, processor
compatibility, driver health, inference correctness, or VRAM estimate.

## Try it without any model or additional packages

```sh
python -S -B -m examples.try_model_input_review
```

Nine independent toy combinations cover valid, mismatched, and
unavailable evidence on both axes; a separate invalid plan pin is
rejected. Only both valid passes. [No-install record](model-input-observed.json).
The fixture consists of invented tiny header data and invented uv
metadata, not a real model or installed environment.

For a separate native integration test (disposable synthetic inputs):

```sh
python -m pip install uv==0.13.15 safetensors==0.8.0 numpy==2.3.5
python -B -m examples.model_input_native_replay
```

The actual uv metadata from four disposable environments is crossed
with actual native Safetensors files having correct or swapped
tensor ownership. Eight real combined CLI calls, two match and six
mismatch. All inputs remain byte-identical after review. The
checker read zero tensor payload bytes. [Native record](model-input-native-observed.json).
The test uses generated local wheels and no model inference or
download. Do not confuse the saved metadata with live runtime import
resolution.
