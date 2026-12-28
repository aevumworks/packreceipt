# Model interface acceptance requires more than matching weights

A lightweight ONNX deployment can fail, or silently change an application's
interpretation, while every initializer byte is identical. This native
CPU fixture creates nine tiny synthetic graphs with identical serialized
initializer bytes, checks each with ONNX 1.20.0, and runs ONNX Runtime
1.23.2 using the CPU provider and invented arrays. There are no downloaded
weights, pretrained models or model-quality claims.

| Graph variant | Relationship-aware interface | Old named caller | Old positional-output caller |
|---|---|---|---|
| Baseline | Pass | Runs | Runs |
| Renamed input | Reject | Fails | Fails |
| Renamed output | Reject | Fails | Runs |
| Swapped output order | Reject | Runs | Runs with reversed values |
| Cast output to double | Reject | Runs | Runs with changed dtype |
| Fixed batch=1 | Reject | Fails for 3 rows | Fails for 3 rows |
| Consistent symbolic rename | Pass | Runs | Runs |
| Split one symbol | Reject | Runs | Runs |
| Initializer also declared as input | Reject | Runs | Runs; now overridable |

Exact-symbol policy separately rejects the consistent symbolic rename.
The original same-symbol graph also accepts mismatched batch dimensions
through broadcasting: symbolic-name relationships are declarations, not
a guarantee of runtime enforcement. Native runtime observations are
separate from the metadata-only acceptance rule.

## Read-only local graph check

```sh
python -m examples.onnx_interface_review delivered.onnx approved.json --require-contract-sha256 PIN
```

Contract schema `packreceipt.onnx-interface.v1`, `symbol_policy`
(exact or relation), and `interface` with ordered inputs/outputs.
Each tensor port declares name, dtype (ONNX TensorProto name), and
shape (ordered integer, null unknown dimension, or `{"symbol":"batch"}`
entries; null unknown rank, [] scalar). Inputs additionally declare
initializer_default. Use independently approved serving-interface
requirements, not a manifest created from a potentially incorrect
delivery after the fact. Relation policy renames symbols consistently
by first occurrence across both port lists; it does not prove execution
shape invariants. Order is intentional for positional consumers.

The checker parses only bounded regular graph bytes, does not execute a
model or open external initializer files, and refuses unsupported
non-tensor/sparse ports or ambiguous names. It does not validate
weights, operators, actual outputs, memory, dynamic-shape safety or
compatibility of arbitrary ONNX models. Exit 0 match, 1 mismatch,
2 unavailable. ONNX is an optional dependency.

```sh
python -m pip install onnx==1.20.0 onnxruntime==1.23.2 numpy==2.5.5 protobuf==7.37.1 ml_dtypes==0.7.0
python -B -m examples.onnx_interface_replay
```

[Recorded nine native controls and four CLI verdicts](onnx-interface-observed.json).
