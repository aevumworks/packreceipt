# Safetensors shape agreement is not tensor value agreement

Actual safetensors NumPy APIs 0.7.0 and 0.8.0, NumPy 2.3.5, tested 84 fictional serializations per version across six finite integer/float dtypes, contiguous/Fortran/transpose/positive-stride/crop/scalar/empty layouts and memory/file APIs. 0.7.0 matched all logical coordinates; 0.8.0 serialized 40 of 84 cases with different logical values despite matching tensor names, dtype and shape. All 168 explicitly copied C-order little-endian controls matched. Each comparison enumerated expected logical coordinates using Python struct, checked raw tensor payload bytes and independently loaded the result using the native library. Only ordinary synthetic, fully allocated arrays were tested; no downloaded model or user tensor involved. Do not infer arbitrary strided/native memory behavior from these bounded tests.

For these finite numeric NumPy arrays, `np.array(a,dtype=a.dtype.newbyteorder("<"),order="C",copy=True)` before saving preserved logical coordinates, including scalar shape and empty tensors. Validate independently after save, rather than assuming equal headers mean equal payloads. This is a bounded local quality qualification, not a general tensor conversion/quantization or performance benchmark; NaN payload and all dtypes/strides are not qualified.

## Read-only independent receiver

Try two real fictional files of the same dtype and shape (one wrong payload, one exact), with Python only:

```sh
python -S -B -m examples.safetensors_payload_receipt examples/safetensors-layout-demo/plan.json examples/safetensors-layout-demo/good.safetensors --sha256 b8b9c05e81a3d7e989164a8d6b7cc55dc15009b3d6fa656fedb3728cf45c99d9
python -S -B -m examples.safetensors_payload_receipt examples/safetensors-layout-demo/plan.json examples/safetensors-layout-demo/wrong.safetensors --sha256 b8b9c05e81a3d7e989164a8d6b7cc55dc15009b3d6fa656fedb3728cf45c99d9
```

Exit 0 matches, 1 differs, 2 unsupported or unavailable evidence. Independently retain the approved logical little-endian tensor hashes, dtype, and shape before serialization. Receiver checks complete tensor roster, exact contiguous declared payload extents and SHA-256 per tensor, not metadata semantics, model correctness, arbitrary bit-packed types, or numerical tolerance. Trusted local stable file, 64 MiB bound, not a sandbox for untrusted tensor inputs.

Replay using isolated installations of safetensors 0.7.0 or 0.8.0 and NumPy 2.3.5, then python -m examples.safetensors_layout_native. Recorded outcomes distinguish the library versions; this repo does not modify safetensors itself.

To produce a new checked tensor from one trusted numeric NPY source, see [NPY staging](NPY-SAFETENSORS-STAGE.md).
