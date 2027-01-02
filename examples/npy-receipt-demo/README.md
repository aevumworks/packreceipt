# Read-only numeric tensor receipt, no install

Python 3.10+ standard library only. Unzip these files into a directory; run
the following from that directory (on Windows, use `py -3` if needed).

```sh
python -I -S npy_safetensors_verify.py source.npy correct.safetensors --source-sha256 e10a1e3f4686213832978e8ffb55da631f2e9dff4888433810786ca0aa494454
python -I -S npy_safetensors_verify.py source.npy wrong.safetensors --source-sha256 e10a1e3f4686213832978e8ffb55da631f2e9dff4888433810786ca0aa494454
```

The first command returns exit 0. The second returns exit 1, even though both
files contain the same 2×2 F32 tensor declaration. The source is a fictional
big-endian Fortran-order NPY file. One delivered tensor has transposed values.
Malformed or unavailable evidence returns exit 2.

For your own files, supply the independently approved source SHA-256, not a
digest obtained from an unverified file after conversion. This verifier
covers trusted single tensors only: NPY 1.0/2.0, signed I16/I32/I64 and finite
F32/F64, up to 2 million elements and 16 MiB input, C or Fortran order,
little or big endian, with at most 10,000 header bytes. No model inference,
arbitrary data, untrusted input, or security claims. No file is modified.
