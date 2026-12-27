# Check public model index-to-header metadata without downloading weights

Use an explicitly approved index SHA-256 and immutable Hugging Face
model commit. The optional standard-library CLI checks declared shard
membership and offsets without materializing model payloads. It supports
public models with a flat `model.safetensors.index.json` weight map.

```sh
python examples/public_safetensors_header_review.py \
  --repo Qwen/Qwen2.5-3B-Instruct \
  --revision aa8e72537993ba99e69dfaafa59ed015b17504d1 \
  --index-sha256 bc8aaa0c87d4335177e01c765f1de0db81661c67c1a72fbfb0d521b09f5ddc56
```

Actual network observation against that [public pinned index](https://huggingface.co/Qwen/Qwen2.5-3B-Instruct/blob/aa8e72537993ba99e69dfaafa59ed015b17504d1/model.safetensors.index.json):
35,581 index bytes, two shard headers of 30,200 and 19,400 bytes, two
eight-byte prefixes, **85,197 application body bytes** total.
Both shard rosters (264 and 170 keys, all BF16 declarations) match
the index. The declared payload total is 6,171,877,376 bytes,
matching the index. [Raw counts and header digests](observed-qwen3b-public-headers.json)
contain no tensor values. The earlier [7B case](SAFETENSORS-SHARD-REVIEW.md)
used a pinned one-model replay and similarly read metadata only.

The tool rejects mutable references, duplicate JSON keys, unsafe or
case-ambiguous shard names, wrong index hashes, or responses that cannot
provide exact HTTP 206 byte ranges. It bounds the index to 1 MiB, each
header to 8 MiB, combined metadata to 16 MiB, the declared key roster
to 100,000 and shards to 64. The transport regression proves six
invalid-response cases never call the body reader; it also checks
short/oversized response bodies and the aggregate budget. Network/body
limits are application-read limits, not a claim about TCP buffering.

Exit 0: the declared metadata matches; exit 1: roster or total-size
mismatch; exit 2: unavailable or invalid review. It does not supply
credentials, access private/gated payloads, or use model inference APIs. No weight payload is
validated or authenticated. It is not a native tensor parser, full shape/dtype
validator, model loader, download verifier or remote code checker. It
cannot establish local delivery integrity; follow up with the local
[shard review](SAFETENSORS-SHARD-REVIEW.md) and an independent byte receipt.

## Optional exact shape × dtype byte-span check

Append `--require-tensor-span-schema` to the pinned metadata command
above. This additionally compares the declared byte span of each
observed tensor with the product of its shape dimensions and the
explicit fixed-byte dtype width. The default roster/offset policy is
unchanged. The stricter check supports BOOL, I/U8, I/U16, F16, BF16,
I/U32, F32, I/U64 and F64, rank at most 64, and nonnegative integer
dimensions within signed 64-bit range. Other dtypes (including
sub-byte forms) and unsupported declarations are unavailable (exit 2)
rather than implicitly treated as passing. Scalar and empty tensor
shapes are handled separately by their normal element counts.

A synthetic native safetensors 0.6.2 / NumPy 2.3.5 fixture contains an
F32 tensor of shape [2,3], a scalar I16, and an empty F16 tensor.
The three candidates have the same file length, tensor keys, offset
spans, and all 26 payload bytes. The test feeds only exact local
prefix/header ranges into the metadata review; the native loader
independently reads each tiny local file. Changing the first tensor's
shape to [2,4] or dtype to F64 leaves the old roster/offset receipt
matching, while the native loader rejects both and the strict header
policy also refuses them. The ordinary valid control is accepted by
both. No remote payload is involved in this experiment.

```sh
python -m pip install safetensors==0.6.2 numpy==2.3.5
python -B -m unittest discover -s tests -p test_public_safetensors_header_review.py -v
```

An independent actual recheck of the pinned Qwen 3B index and both headers
with strict mode passed all 434 BF16 declarations, using the same 85,197
metadata body bytes. Excluding the added verification field, the new report
exactly matches the earlier observation, including both header SHA-256 values.
See [the recorded strict result](observed-qwen3b-span-headers.json). No tensor
payload was read. A second actual strict replay of the pinned Qwen
2.5-7B-Instruct revision a09a35458c702b33eeacc393d103063234e8bc28
with approved index SHA-256
`624bf7c47cd12468fdc16e38a47cf4f19e0415b859a223ba3c027eed2f0e1028`
also passed 339 BF16 declarations across four shards. The [strict report](observed-qwen7b-span-headers.json)
records 66,616 metadata-body bytes, 15,231,233,024 declared payload bytes
(not read), and each previous header digest unchanged.

This is a bounded arithmetic consistency check, not general native
format validation; the native parser may enforce additional constraints.
A positive strict result does not establish that tensor values are
correct or authentic, all tensors can be loaded, or a model will run.
