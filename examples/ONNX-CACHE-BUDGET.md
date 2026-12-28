# Quantized weights do not guarantee quantized cache tensors

Four actual public graph files are pinned in the earlier
[external range research](ONNX-EXTERNAL-RANGE-REVIEW.md#actual-public-model-graph-metadata-before-external-payload-download).
Their digests and byte lengths are checked again. Only 1,631,453 graph
bytes were downloaded. No external weight file was opened, no model
executed, and no GPU/runtime memory was measured.

The following table sums the declared **past_key_values input tensors
only**, with explicit batch=1 and past_sequence_length=4,096. Fixed
head counts, per-head width and dtype are taken directly from the exact
pinned graph. This is logical tensor storage, not actual total memory,
allocator reservation, KV cache implementation, attention workspace,
logits, weights, output cache coexistence, or a deployment guarantee.

| Pinned variant | Past input ports | Cache dtype | Logical bytes / token | 4096-token logical storage |
|---|---:|---|---:|---:|
| Qwen2.5-1.5B FP16 graph | 56 | FLOAT32 | 57,344 | 224 MiB |
| Qwen3-1.7B FP16 graph | 56 | FLOAT16 | 114,688 | 448 MiB |
| Llama-3.2-1B FP16 graph | 32 | FLOAT16 | 32,768 | 128 MiB |
| Llama-3.2-1B Q4 graph | 32 | FLOAT32 | 65,536 | 256 MiB |

The two Llama graphs are from the same pinned repository revision.
The Q4 graph's declared incoming cache bytes are **twice** the FP16
variant for this assumption, despite smaller advertised weight
payloads. Interface comparison independently rejects dtype changes
in both the inputs and outputs. A 200 MiB logical past-cache-only
policy passes FP16 and rejects Q4 in actual receipt CLI runs.
This is not a statement about every Q4 export or total VRAM.

## Budget your explicitly selected input or output ports

```sh
python -m examples.onnx_port_budget graph.onnx approved-contract.json --require-contract-sha256 PIN
```

Contract schema `packreceipt.onnx-port-budget.v1` contains
`graph_sha256`, ordered `selected` (list of records with role
inputs/outputs and exact tensor name), `symbols` (explicit exact
dimension-label integer assignments), and `limit_bytes`. A symbol
such as `past_sequence_length + 1` is an opaque label, not something
the tool evaluates. Unassigned/unused symbols, unknown dimensions,
non-fixed-width dtype, duplicate selections, unknown ranks and
arithmetic overflow refuse. Graph bytes are read only once and pinned
before parsing; no external data is loaded or execution performed.
Exit 0 within logical-byte budget, 1 over, 2 unavailable.
Do not use this number as a measured memory bound.

Obtain only the four exact graph files using the pinned commands
in [ONNX external range review](ONNX-EXTERNAL-RANGE-REVIEW.md#multi-shard-and-quantized-model-controls), then run:

```sh
python -m pip install onnx==1.20.0
python -B -m examples.public_onnx_cache_budget --graph-dir graph-only
```

[Recorded metadata-only results](public-onnx-cache-budget-observed.json).
