# Preserve a numeric NumPy file when staging Safetensors

A file can preserve tensor names, dimensions, and dtype while changing the
logical order of the values. This narrow producer complements the independent
[logical-payload receipt](SAFETENSORS-LAYOUT-RECEIPT.md).

Use a trusted, pinned numeric NPY file; no pickle, structured dtype, complex,
unsigned, or nonfinite arrays. The current profile supports signed 16/32/64-bit
integers and finite 32/64-bit floating point, NPY 1.0 and 2.0, rank at most 16,
2 million elements and 16 MiB source bytes. Scalar, empty, little/big-endian,
and Fortran-order arrays are covered. An independent logical coordinate walk
computes the expected little-endian payload before copying the array into
contiguous C order. Both native readback and the raw payload receipt must
agree. Existing destinations are never replaced; the destination filesystem
must support hard links. Use a directory you control, not concurrently
modified or untrusted input paths. This is not an arbitrary checkpoint
converter, a guarantee about model inference, or a security sandbox.

From the repository root, with Python, NumPy and Safetensors installed:

```sh
python -m examples.npy_safetensors_stage input.npy delivered.safetensors --source-sha256 <approved-source-hex-digest>
```

Required: an independently established SHA-256 for the approved input.
Success prints the source and delivered file digests, logical tensor receipt
and source layout. Refuse unknown source digests, unsupported data, extra
bytes, or output conflicts.

The test matrix uses actual numeric NPY and Safetensors files with NumPy 2.3.5
and Safetensors 0.7.0 / 0.8.0. Across these two versions: 56 successful
conversion cases, 56 existing destination refusals, plus nonfinite, text,
object, pin, trailing-byte and signed-zero controls. All test fixtures are
invented. Run:

```sh
python -m unittest examples.test_npy_safetensors_stage
```

## Independently verify without NumPy or Safetensors

[Download the small receipt kit](npy-safetensors-receipt.zip) and unzip it.
It includes a Python standard-library script, actual source and two actual
delivered tensors. Run the two commands in its README. This verifier
decodes the bounded NPY header and independently maps logical coordinates
to stored offsets; it does not rely on NumPy to compare the conversion.
Across NumPy 2.3.5 and Safetensors 0.7.0 / 0.8.0, 160 correctly converted
files passed and 160 wrong files failed the exact payload check. It also
rejects a mismatched source pin and trailing payload; signed zero is preserved.
