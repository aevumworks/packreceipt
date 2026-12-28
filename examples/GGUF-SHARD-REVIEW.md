# Numbered GGUF delivery acceptance

From the current development checkout (not the published v0.1.0 release):

```sh
python -S -m packreceipt gguf-shard-review model-00001-of-00002.gguf
python -S -m packreceipt gguf-shard-review model-00001-of-00002.gguf --approved approved.json
```

The independently approved JSON is an object mapping each exact adjacent
filename to its lowercase full-file SHA-256. Do not generate approval from
the candidate delivery itself. Structure mode reads bounded headers and
checks filename/index/count, global tensor names and union count. Identity
mode additionally reads and hashes every byte in each structurally accepted
shard, without loading tensors into GPU memory. A reused shard with an
unchanged approved digest need not be downloaded again. Exit 0 means the
requested checks passed, 1 means a delivery failed, and 2 means invalid
arguments or approved roster. Without approved pins, identity is null.

This supports ordinary nonempty numbered GGUF v3 little-endian shards, not
external per-layer-table overrides, projectors, empty shards, inference,
model quality, or runtime compatibility. Review stable files; the file
stat checks are not an atomic filesystem snapshot.

`python -m examples.gguf_shards_native` (gguf 0.17.1, NumPy 2.5.5)
creates tiny invented tensor arrays using actual GGUFWriter. The six
conditions include a same-size/same-header payload substitution (structure
passes, identity fails), missing shard, repeated index, duplicate name,
and a newly approved first shard paired with an unchanged second shard.
No native llama.cpp merge, actual model weights, or GPU inference is used.
