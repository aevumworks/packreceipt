# Safetensors local shard index acceptance

A successful open of every individual weight file is not enough to
establish that a model's tensor keys remain in their indexed shards.
This packages the existing [native local membership check](SAFETENSORS-SHARD-REVIEW.md) and the public-header study’s core ideas into a dependency-free local CLI, adding exact file extent, explicit roster and index pin evidence. This is a header-only check for trusted local, already-downloaded
shards. It does not download a model, read weight values, initialize
a model or reserve GPU memory.

Motivation: [Hugging Face Hub #4725](https://github.com/huggingface/huggingface_hub/issues/4725)
describes the distinction between individual metadata and cross-shard
membership. That issue is closed; we are not reproducing or claiming
a current Hub API bug. The file format's metadata layout is documented
in [Safetensors metadata parsing](https://huggingface.co/docs/safetensors/main/en/metadata_parsing).

```sh
python -S -B -m packreceipt.safetensors_index_review model.safetensors.index.json \
  --shard model-00001-of-00002.safetensors \
  --shard model-00002-of-00002.safetensors \
  --require-index-sha256 APPROVED_INDEX_SHA256
```

Supply the complete actual shard file roster, not merely the names one
chooses to trust from the candidate index. Pin an independently
approved index before delivery. Basenames must match the literal
index filename; only exact top-level shard names are covered. Case-folded filename collisions are refused.
The checker compares every tensor key and its actual shard owner,
duplicates, missing/extra keys and shards, declared total size when
present, and exact header shape/byte extents against file length.
The supported dtype subset includes BOOL, ordinary signed/unsigned
8–64 bit integers, F16, BF16, F32, F64. Other encodings return
unavailable rather than an approximation.

Exit 0 matches; 1 mismatched supplied roster/declarations; 2 invalid or
unavailable file/header/approval. The CLI is read-only and reports
`payload_bytes_read=0` because it reads only the 8-byte prefix and
JSON header of each supplied shard. Header reads are bounded (16 MiB
per file, 128 MiB combined, 200,000 tensor entries). File length
is obtained from the opened file descriptor. These are operational
limits for a stable trusted local folder, not a parser security audit.
Matching the header neither authenticates weights nor establishes
numerical correctness, architecture compatibility, inference fidelity,
or exact VRAM use.

## Native test

```sh
python -S -B -m unittest discover -s tests -p test_safetensors_index_review.py
python -m pip install safetensors==0.8.0 numpy==2.3.5
python -B -m examples.safetensors_native_replay
```

Eight invented cases use native Safetensors 0.8.0 generated arrays,
including an empty tensor and scalar. Every supplied file opened
individually via the native API. Correct ownership passed, while
equal-size swapped owners, missing indexed key, omitted index key,
extra shard, missing shard, incorrect total size, and duplicate tensor
across shards all failed. In the swapped case even the declared
40-byte payload total remains correct; only exact ownership reveals
the change. No model weights from a third party were downloaded.
The [capture](safetensors-index-observed.json) records eight actual CLI
decisions and native key rosters. This is local header evidence, not
a complete model acceptance guarantee.


## No-install trial and packaged command

Run `python -S -B -m examples.try_safetensors_index` from the source
or source bundle. It constructs two invented four-byte weight tensors
using only the standard library, preserves the approved index, and
checks five actual CLI outcomes: exact match, equal-sized shard swap,
duplicate tensor, truncated shard and wrong approval pin. [Recorded
trial](try-safetensors-index-observed.json).

In a built development zipapp use
`python packreceipt-0.1.1.dev0.pyz safetensors-index-review ...`;
the installed development wheel exposes the same subcommand as
`packreceipt safetensors-index-review ...`. These are development-source
features, not a claim about a previously published release. No tensor
library is needed to run the checker.
