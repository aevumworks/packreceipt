# Verify cache routing independently of cache shape and logical bytes

An application can pass all shape, dtype and byte-budget checks while
feeding the wrong layer's or K/V role's state back to its next step.
[ORT GenAI config](https://onnxruntime.ai/docs/genai/reference/config.html)
specifies separate state names; [ORT I/O binding](https://onnxruntime.ai/docs/performance/tune-performance/iobinding.html)
supports explicit names. Neither implies that an arbitrary decoder wrapper
has wired those names correctly.

An actual ONNX Runtime 1.23.2 CPU fixture uses four named Concat branches,
two layers and independently distinct invented state markers. Each of six
cases runs two graph steps. Every final tensor has shape [1,1,3,1], float32,
and the four tensors total 48 logical bytes.

| Application routing | Wrong state slots |
| --- | ---: |
| Correct by name | 0 |
| Reversed requested output order, by name | 0 |
| Reversed requested output order, by position | 4 |
| Swap one layer's key/value | 2 |
| Swap layers | 4 |
| Duplicate previous output | 1 |

The native graph and expected markers are unchanged across cases. Exact
per-slot values are checked against an independent arithmetic oracle.
The standalone route receipt agrees with all six cases; the actual CLI
returns 0 for the two exact routes and 1 for four mismatches.

Supply independently approved, explicit graph input / previous output
name pairs and a graph SHA-256, then instrument the decoder to record the
routes it actually uses. Both documents have this format:

```json
{"schema":"packreceipt.onnx-cache-route.v1","graph_sha256":"GRAPH_SHA256",
 "routes":[{"input":"past_key_values.0.key","previous_output":"present.0.key"}]}
```

```sh
python -S -m examples.onnx_cache_route_review approved.json observed.json \
  --graph model.onnx --require-approved-sha256 APPROVED_JSON_SHA256
```

Exit 0 requires exact named mapping independent of enumeration order; 1
reports missing, unexpected, wrong or reused output routes; 2 refuses
malformed/ambiguous evidence or wrong pins. Reads only a bounded local graph
file (16 MiB) for its own digest, never external weight data. It checks a
declared observation, not the ground truth of an uninstrumented application;
it does not establish tensor value integrity for arbitrary payloads or
storage aliasing, memory usage, language-model quality, or an ORT defect.

Run `python -m examples.onnx_cache_route_replay` with ONNX 1.20.0,
ORT 1.23.2 and NumPy 2.5.5 to replay the invented synthetic experiment
([normalized observations](onnx-cache-route-observed.json)). No real model
or inference API is used.
