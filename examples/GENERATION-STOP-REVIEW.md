# Check the declared model termination token vocabulary

The pinned public Qwen2.5-1.5B-Instruct and Qwen3-1.7B-ONNX files
used in [the chat-token study](CHAT-TOKEN-REVIEW.md) have an additional
independent deployment boundary: **the model config's EOS scalar is not
the generation config's complete stop-token set**.

Actual Transformers 4.57.1 loaders on both pinned directories:

| Source | EOS tokens |
| --- | --- |
| Tokenizer and model config | 151645 (im_end) |
| Explicit generation config | 151645 (im_end), 151643 (endoftext) |
| GenerationConfig.from_model_config | 151645 (im_end) |

The actual local tokenizers encode each marker to its declared single
token. In five invented token traces per model, our independent
first-declared-stop check changes in two cases per model (four of ten
total): a secondary marker preceding a primary marker, and a secondary
marker with no following primary marker. This is a diagnostic
declaration replay, not evidence about model-generated token frequency,
wall-clock latency, or an inference engine's stopping implementation.

To verify a candidate config against independently approved bytes:

```sh
python -S -B -m packreceipt generation-stop-review approved-generation.json candidate.json --require-approved-sha256 APPROVED_SHA256
```

The same command is available in the portable zipapp and installed console; the earlier example module remains a compatibility entry point.
The tool reports missing and unexpected EOS IDs, rejects absent,
invalid or duplicate declarations, and ignores list ordering. It does
not infer stops from padding, edit configs, load weights, or authorize
deployment. Exit 0 = same declared set; 1 = differs; 2 = invalid/unpinned.

[Native offline replay](public_generation_stop_replay.py) |
[Recorded proof](public-generation-stop-observed.json).
