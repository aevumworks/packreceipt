# The same ONNX graph can load different weights

An ONNX model can reference external tensor bytes by location, offset
and length. The [external-data format](https://onnx.ai/onnx/repo-docs/ExternalData.html)
separates tensor metadata from its external payload. A graph hash or
a successful checker result does not establish exact delivered weights.

```sh
python -m pip install onnx==1.20.0 numpy==2.5.5
python -m examples.onnx_external_range_review approved/model.onnx received/model.onnx
```

The receipt requires byte-identical graphs and an independent approved
model folder. It parses graph metadata without loading external data,
then hashes only its explicitly declared top-level external initializer
ranges. It reports the exact tensor whose bytes differ, whose file is
missing, or whose declared range extends beyond the file. Exit 0 means
all selected ranges and the graph agree; 1 means a difference; 2 means
the review is unavailable (including missing approved evidence).

Scope: trusted, ordinary local graph files up to 16 MiB; external
initializer basename plus explicit decimal offset/length only, with
at most 4096 ranges and 512 MiB total selected bytes. Tensor/graph
attributes, functions, sparse initializers and training graphs are
outside the scope. Nested locations, symlinks and unsupported metadata
are refused. Only the declared byte ranges are read, in bounded chunks;
no inference or external model execution is performed. This check
does not validate tensor data types, graph semantics, all model files,
or prove a model is safe. Use the whole-folder receipt independently
when changes anywhere in the package matter.

## Native reproduction

```sh
python -m pip install onnx==1.20.0 onnxruntime==1.23.2 numpy==2.5.5
python -m unittest discover -s tests -p test_onnx_external_range_review.py -v
```

The authored graph adds a two-element float32 initializer W to
[10,20]. W lives in bytes [8,16) of a 24-byte external file. All five
physical graph files are byte-identical, and metadata-only load
succeeds for each. The actual ONNX 1.20.0 checker, full loader and ONNX
Runtime 1.23.2 CPU results:

| Fixture | Checker | Full loader | CPU output | Selected-range receipt |
| --- | --- | --- | --- | --- |
| Approved | pass | pass | [11,22] | match |
| Changed unused prefix | pass | pass | [11,22] | match |
| Changed selected float bytes | pass | pass | [14,25] | different |
| Truncated selected range | pass | pass | unavailable | truncated |
| Missing external file | fail | fail | unavailable | missing |

The complete package byte hash changes in the prefix control although
the selected range and output do not. The two acceptance policies answer
different questions. Only the tiny manufactured model is executed in
the test; this is not a universal promise about checker or runtime
behavior, every ONNX version, valid model structure, or model accuracy.
