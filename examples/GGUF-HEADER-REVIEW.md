# Inspect GGUF quantization and tensor ranges before running a model

A GGUF filename such as Q4_K_M is not a promise that every tensor is
stored in four bits. A readable header also does not prove that declared
tensor extents are disjoint or aligned.

Two official GGUF files from
[Qwen2.5-1.5B-Instruct-GGUF at the pinned revision](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF/tree/91cad51170dc346986eccefdc2dd33a9da36ead9)
were examined using exact HTTP Range responses for only the 5,950,496-byte
header of each file. The initial exploratory prefix was 8 MiB per file;
the independent hosted replay fetches only the exact headers. LFS file
digests and full model content are not verified by this experiment.

| Variant | Quantized tensor types/counts | F32 count | Declared tensor payload | Payload bits/element |
| --- | --- | ---: | ---: | ---: |
| Q4_K_M | Q4_K:169, Q6_K:29 | 141 | 1,111,370,240 bytes | 5.0031 |
| Q8_0 | Q8_0:198 | 141 | 1,888,581,632 bytes | 8.5019 |

Both contain 339 declared tensors and 1,777,088,000 elements. Q4_K_M
declares exactly 1,117,320,736 total file bytes (~1.04 GiB); Q8_0 declares
1,894,532,128 (~1.76 GiB). These include metadata/alignment; none is measured
runtime VRAM, RAM or performance. The GGUF quantized blocks themselves
contain scales and other overhead.

The independent bounded reader matches every name, shape, quantization
type, relative data offset and byte length of all 339 tensors for each
variant when compared with [gguf](https://github.com/ggml-org/llama.cpp/tree/master/gguf-py)
0.17.1. For the native metadata-only comparison, two sparse files are
constructed locally from the exact real header and invented zero placeholders
of the declared total length. No genuine tensor payload is read by the
native reader or used for inference.

The same native reader can open two invented two-tensor layouts with
overlapping or unaligned offsets. Our structural gate refuses both.
The aligned control passes both; an out-of-file extent fails both.

## Local use (Python 3.10+, no installation or inference)

```sh
python -S -m packreceipt gguf-header-review ./model.gguf
```

By default the reader inspects only a bounded header and uses the size of
the local file. It reports tensor counts and byte ranges; optional
`--include-tensors` includes the full named declarations. It reads no
tensor payload and writes nothing. Exit 0 means the declared extents satisfy
this supported policy, not that weights are correct. Exit 2 refuses malformed,
unsupported, overlapping, unaligned or out-of-file declarations.

A separate, explicit header-only mode requires an independently obtained
header SHA-256 and declared remote file size:

```sh
python -S -m packreceipt gguf-header-review header.gguf \
  --declared-file-size FILE_BYTES --require-header-sha256 HEADER_SHA256
```

For the two pinned public files, the [replay and digest pins](public_gguf_header_replay.py)
compare exact per-tensor metadata and record [normalized results](public-gguf-header-observed.json).
See the [GGUF specification](https://github.com/ggml-org/ggml/blob/master/docs/gguf.md)
for the format and block layout. This example only supports little-endian
v3 and an explicit quantization table matching gguf 0.17.1, limits header
size to 16 MiB and refuses unknown layouts. It is not a general parser or
security scanner; skipped metadata content, payload hashes, tokenizer
semantics, architecture completeness, runtime compatibility and memory
requirements need separate checks. Unused gaps/tail bytes are not hashed.

The supported development command also ships in newly built PackReceipt
zipapps and wheels. The old source example remains a compatibility alias.
From a built development zipapp: `python packreceipt-0.1.1.dev0.pyz gguf-header-review model.gguf`.
The published v0.1.0 release is unchanged and does not provide this command.
