# One offline model delivery: three independent checks

Use one pre-approved **output** checkpoint as the reference (e.g. the
model you have already validated for export). Keep its index and pinned
byte manifest outside the received directory. This guide connects
PackReceipt's shard-index and byte acceptance with BatchReceipt's
per-file tensor-schema check.

## Actual local replay

Two synthetic 88-byte shards and an unchanged index, created with
safetensors 0.6.2 and NumPy 2.3.5, were delivered four ways. The two
successive runs produced identical JSON. [Raw observation](observed-checkpoint-delivery.json)
records the individual schema exit codes:

| Delivery | Index membership | Per-shard schema | Pinned bytes |
| --- | ---: | ---: | ---: |
| Exact | 0 | 0 | 0 |
| Swap shard tensor assignments | 1 | 1 | 1 |
| Change a weight's F32 dtype to I32 | 0 | 1 | 1 |
| Change weight values, same dtype and shape | 0 | 0 | 1 |

All four cases retain both shard filenames and their exact file sizes.
The later checks intentionally cover a different claim. A successful
index check is not a schema check, and a successful schema check is not
a content check. An exact byte receipt alone would also catch every
altered file here; the other checks explain *what kind* of mismatch
occurred rather than replace the byte pin.

## Repeat with two local source checkouts

Use recent development source, not the older published previews.
For the original experiment, PackReceipt's verifier source was
[3f290fa](https://github.com/aevumworks/packreceipt/tree/3f290fa2357340c43c46b488e844ef2b853afc0e)
and BatchReceipt was
[2019d2c](https://github.com/aevumworks/batchreceipt/tree/2019d2ca2032b49d5579bd706d7e207d301dfdc5).
The replay script is in the newer PackReceipt source containing this guide.

```sh
git clone https://github.com/aevumworks/packreceipt.git
git clone https://github.com/aevumworks/batchreceipt.git
cd batchreceipt
git checkout 2019d2ca2032b49d5579bd706d7e207d301dfdc5
cd ../packreceipt
python -m pip install safetensors==0.6.2 numpy==2.3.5
python -B examples/checkpoint_delivery_replay.py --batchreceipt-dir ../batchreceipt
```

Only fictional local tensors are created. No GPU, model weights,
remote inference, private files or API keys are used. The replay
creates and removes its own temporary directory. Exit 0 indicates all
four expected observations, not that every candidate passed acceptance.
See the [index receipt](SAFETENSORS-SHARD-REVIEW.md) and
[per-file schema receipt](https://github.com/aevumworks/batchreceipt/blob/2019d2ca2032b49d5579bd706d7e207d301dfdc5/examples/SAFETENSORS-SCHEMA-RECEIPT.md)
for individual command usage and limits. This experiment does not
evaluate model quality, authorize a changed checkpoint, or authenticate
the origin of a reference.
