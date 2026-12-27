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
at most 4096 ranges and 512 MiB total selected bytes. External tensor/nested graph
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

## Check declared lengths before obtaining weights

Byte equality to an approved range does not establish that its declared
length can hold the tensor described by the graph. Use a separate
metadata-only check for explicitly sized, ordinary fixed-width numeric
initializers:

```sh
python -m examples.onnx_external_range_review model.onnx --shape-only
```

This check never opens the external file. It compares the declared
length with the product of declared dimensions and the explicit
fixed-width dtype size. Scalar numeric tensors use one element.
Zero-sized or negative dimensions, packed types (for example INT4),
string, complex and unrecognized types or missing/zero explicit lengths
are unavailable (exit 2), not matches. The supported explicit widths
are listed in the source; a passing shape check says nothing about
the existence, identity, contents or alignment of the external file.

Native ONNX 1.20.0 / ONNX Runtime 1.23.2 CPU produced another useful
distinction. For a two-value float32 tensor, the expected size is eight
bytes. The table uses the same 24-byte weights file with a prefix,
three actual floats and a tail. Only the explicit length changes:

| Declared length | Checker + full load | Materialize via NumPy helper | CPU runtime | Metadata-only gate |
| --- | --- | --- | --- | --- |
| 4, 7, 9 or 12 | pass | fails | fails | different |
| 8 | pass | [1,2] | [11,22] | match |
| 0 or omitted | pass | fails | [11,22] | unavailable |

The runtime in this particular fixture infers the needed size for
zero/omitted length, whereas native full loading followed by tensor
materialization does not yield the expected two-value array. An
unavailable result is therefore deliberate for these nonexplicit
ranges, rather than treating those representations as invalid models.
Neither checker success nor an exact matching graph by itself provides
all the loader semantics. The metadata-only check is not a graph
validator, and the actual runtime test executes only the authored
two-float model.

```sh
python -m unittest discover -s tests -p test_onnx_external_shape_length.py -v
```


## Actual public model graph metadata, before external-payload download

The two pinned Hugging Face model graph files below are small compared
with their independently listed external payloads. Only the graph files
were downloaded; no external weights were fetched or model executed.
Inline graph constants may be present.

| Pinned model (FP16 graph) | Graph bytes | External initializer declarations | Explicit declared bytes / maximum end |
| --- | ---: | ---: | ---: |
| [Qwen2.5-1.5B-Instruct](https://huggingface.co/onnx-community/Qwen2.5-1.5B-Instruct/tree/d54957e3af1be04546436e874a60fe386041b244/onnx) | 1,098,300 | 284 | 3,104,177,152 |
| [Qwen3-1.7B-ONNX](https://huggingface.co/onnx-community/Qwen3-1.7B-ONNX/tree/3231b522c6e703b2f9b3cd8ea27426a1289a02f2/onnx) | 275,553 | 256 | 3,451,621,376 |

All 540 scoped explicit FP16 lengths matched the declared shapes.
For each, the maximum external end matched the size listed by that
repository for model_fp16.onnx_data. This is a metadata observation,
not evidence the remote file's content is correct. Graph SHA-256:

- Qwen2.5: `5b8e920affc39b892c54cb2109f9357405f45aa1a055136fcf2f598cae14b659`
- Qwen3: `4962fda65ca44ce1a47eb4af5c2af6b1e643417640819c298df12ea9b6eea955`

Shape-only mode now permits up to 16 TiB of *declared* bytes because
it performs arithmetic instead of reading weights; the actual
range-byte comparison keeps its separate 512 MiB read budget. Ordinary
inline tensor attributes are allowed; external tensor attributes,
nested graphs and sparse attributes still refuse the narrow review.
Location summaries include count, declared byte sum and maximum end
(not a union length or a guarantee of disjoint ranges).

### Multi-shard and quantized model controls

A second actual public snapshot checks two Llama-3.2-1B-Instruct
variants from the same [pinned repository revision](https://huggingface.co/onnx-community/Llama-3.2-1B-Instruct/tree/82ac69368916173bad498ad390290faab92d4fb0/onnx).

| Variant | Graph bytes | Scoped declarations | External location | Declared bytes / maximum end |
| --- | ---: | ---: | --- | ---: |
| FP16 | 108,488 | 119 | model_fp16.onnx_data | 2,089,918,464 |
| FP16 (same graph) | — | 29 | model_fp16.onnx_data_1 | 398,487,552 |
| Q4 | 149,112 | 260 | model_q4.onnx_data | 1,692,672,000 |

Both graphs pass metadata-only shape checking. Q4 checks the declared
storage tensors, not logical four-bit parameter counts or numerical
accuracy. Each location is compared independently against the pinned
repository listing, not just against a combined total. The test
rejects replacing two expected shards with one same-total shard,
or shifting one byte from one advertised size to another.

Graph SHA-256:

- Llama FP16: `561ac10639085ebaec099ab2b498ba7bd2b98f4683a2f1d08fe2e3329599e925`
- Llama Q4: `a3a6f10916f79379d15cfa9270b7be0d09be2b80fe0872bd7030eaf9001baf46`

Across the four graph files, only 1,631,453 graph bytes were downloaded
to inspect 948 declarations across five external payload locations
(10,736,876,544 bytes in the listings). These are comparisons of
metadata, not external payload integrity, a real inference test,
or a claim that every public model uses this representation.

Replay the exact pinned observations by obtaining just the four listed graph files:

```sh
mkdir -p graph-only
curl -fL --max-filesize 1098300 'https://huggingface.co/onnx-community/Qwen2.5-1.5B-Instruct/resolve/d54957e3af1be04546436e874a60fe386041b244/onnx/model_fp16.onnx' -o graph-only/Qwen2.5-1.5B-Instruct.onnx
curl -fL --max-filesize 275553 'https://huggingface.co/onnx-community/Qwen3-1.7B-ONNX/resolve/3231b522c6e703b2f9b3cd8ea27426a1289a02f2/onnx/model_fp16.onnx' -o graph-only/Qwen3-1.7B-ONNX.onnx
curl -fL --max-filesize 108488 'https://huggingface.co/onnx-community/Llama-3.2-1B-Instruct/resolve/82ac69368916173bad498ad390290faab92d4fb0/onnx/model_fp16.onnx' -o graph-only/llama-model_fp16.onnx
curl -fL --max-filesize 149112 'https://huggingface.co/onnx-community/Llama-3.2-1B-Instruct/resolve/82ac69368916173bad498ad390290faab92d4fb0/onnx/model_q4.onnx' -o graph-only/llama-model_q4.onnx
python -m examples.public_onnx_graph_replay --graph-dir graph-only
```

The local replay verifies all four graph digests and compares their declarations
with the pinned repository listing sizes; it never contacts the network
itself or opens an external tensor file. The public graph bytes themselves
are not redistributed in this repository. See the [observed JSON](public-onnx-graph-observed.json).
