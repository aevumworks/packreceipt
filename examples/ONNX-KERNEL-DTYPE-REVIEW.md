# Check executed operator precision, not just model input/output dtype

A successful CPU execution with FP16 inputs and outputs does not show that
the selected kernel actually received FP16 inputs. A runtime can introduce
casts even with ordinary graph optimization turned off.

Four public, revision-pinned ONNX graph files were inspected without weights
in the [cache budget study](ONNX-CACHE-BUDGET.md). The Qwen3-1.7B and Llama
3.2-1B FP16 graphs declare FP16 at their GroupQueryAttention and
SkipSimplifiedLayerNormalization inputs; the Llama Q4 graph declares FP32
at those same operator kinds. The following **invented tiny controls** test
those two operator kinds independently, not the full public models.

Actual CPU execution on Linux, CPython 3.12:

| Selected operator / declared first-input dtype | ORT 1.18.1 | ORT 1.23.2 |
| --- | --- | --- |
| GroupQueryAttention / FP32 | FP32, 0 casts | FP32, 0 casts |
| GroupQueryAttention / FP16 | FP32, 6 casts | FP16, 0 casts |
| SkipSimplifiedLayerNormalization / FP32 | FP32, 0 casts | FP32, 0 casts |
| SkipSimplifiedLayerNormalization / FP16 | FP32, 4 casts | FP16, 0 casts |

Both versions passed the independent numerical, output shape and output
dtype checks in all eight runs (each graph with ORT_DISABLE_ALL and
ORT_ENABLE_ALL). The older runtime's FP16 output is nevertheless insufficient
evidence of FP16 kernel inputs. A separate Constant graph also executes
correctly in both versions despite no direct CPU Constant registry entry.

Use a locally produced ORT profiling JSON and an independently approved
operator, expected first-input dtype and exact invocation count:

```sh
python -m examples.onnx_kernel_dtype_review profile.json \
  --operator GroupQueryAttention --dtype float16 --count 1
```

Exit 0 means the selected kernel-time events match the required first-input
dtype, provider and count. Exit 1 reports mismatch (including missing
evidence); exit 2 refuses malformed or oversized evidence. The default
required provider is CPUExecutionProvider. This is a read-only, no-dependency
profile receipt: it cannot establish profile provenance, prove which model
was executed, determine accumulation precision, measure VRAM, or guarantee
performance or full model compatibility. It does not inspect other input
slots. Keep privately generated profiles local.

The controlled experiment can be reproduced with two isolated Python 3.12
environments and the exact pinned ONNX/ORT versions below. Generate four tiny
models in the modern environment, then run the identical files in either.
The older environment does not import ONNX.

```sh
python -m pip install onnx==1.20.0 onnxruntime==1.23.2 numpy==2.5.5
python -m examples.onnx_kernel_dtype_replay make ./invented-models
python -m examples.onnx_kernel_dtype_replay run ./invented-models
# In a separate Python 3.12 environment:
python -m pip install onnxruntime==1.18.1 numpy==1.26.4
python -m examples.onnx_kernel_dtype_replay run ./invented-models
```

Normalized [older observations](onnx-kernel-118-observed.json) and
[newer observations](onnx-kernel-123-observed.json) contain selected events,
not timing or raw profile contents. The test graph files contain no public
model weights and make no inference request.
