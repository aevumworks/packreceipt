# A complete shard roster is not a checkpoint index receipt

A multi-file model delivery can contain every declared file and every
expected tensor name in aggregate, but place tensors in the wrong shards.
A consumer consulting the checkpoint's approved `weight_map` needs the
specific tensor-to-file assignment, not just counts.

As a real public index example, Qwen2.5-7B-Instruct's [pinned model
index](https://huggingface.co/Qwen/Qwen2.5-7B-Instruct/blob/a09a35458c702b33eeacc393d103063234e8bc28/model.safetensors.index.json)
is 27,752 bytes (SHA-256
`624bf7c47cd12468fdc16e38a47cf4f19e0415b859a223ba3c027eed2f0e1028`).
Its 339 keys map to four shards with counts 82, 97, 97 and 63.
In the initial replay only the public JSON index was fetched and parsed; no
weights were downloaded or validated, and no defect in that model is asserted.

A subsequent remote metadata-only replay of that exact public revision
requested the eight-byte length prefix and then the exact declared header
range of each shard, accepting only HTTP 206 with matching Content-Range.
It read **66,616 application body bytes** including the index and headers,
versus **15,231,233,024 bytes of header-declared tensor payload**. All four
header key rosters matched the index (82, 97, 97, 63), all 339 declared
dtypes were BF16, and the declared payload total matched the index.
The actual payload was not read, hashed, or validated.

[Recorded counts and header digests](observed-qwen-public-headers.json)
and [the pinned replay](qwen_public_header_replay.py) are available for
independent verification. A [reusable pinned-model CLI](PUBLIC-SAFETENSORS-HEADER-REVIEW.md) also supports other public model revisions. To repeat the fixed 7B replay (optional public network access):
`python examples/qwen_public_header_replay.py`. It refuses a non-exact
range response before reading its body, checks bounded metadata and
contiguous declared offsets, and reports unavailable rather than reading
whole shards. This is a narrow metadata observation, not a native
safetensors loader, tensor shape/byte-size validator, or remote payload
integrity check. Do not infer that a local copy has been delivered.

A native safetensors 0.6.2 / NumPy 2.3.5 synthetic replay creates two
equal-size shards each containing one tensor. Swapping the two tensor
assignments preserves both filenames, each file's byte size, the global
set of loadable tensor names and the per-shard tensor counts. The approved
mapping receipt passes the original delivery and rejects both wrong
assignments. Missing and extra shard files also fail.

```sh
python -m pip install safetensors==0.6.2 numpy==2.3.5
python examples/safetensors_shard_review.py approved-model.safetensors.index.json received/
python -m unittest discover -s tests -p test_safetensors_shard_review.py -v
```

Exit 0 means exact membership in the approved flat shard roster; exit 1
means a mismatch; exit 2 is an unavailable/invalid review.
The optional tool uses native safetensors metadata, without materializing
tensor values. It accepts up to 1,024 flat shard names and 100,000 keys,
with separate 8 MiB index/header caps, rejecting duplicate JSON keys,
ambiguous casefolded names, path references and symbolic-link shard files.
Keep sensitive names and reports local; use trusted stable files in a
dedicated delivery directory. This is not a full model loader, dtype/shape
or tensor-value verifier, a metadata total-size validator, authenticity
proof, or untrusted-file sandbox. Pair with an independently approved
PackReceipt byte manifest for exact payload identity.
