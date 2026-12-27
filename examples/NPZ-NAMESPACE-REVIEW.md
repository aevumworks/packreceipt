# An NPZ archive can retain two arrays but expose the same array twice

NumPy [documents NPZ as an archive of named NPY arrays](https://numpy.org/doc/stable/reference/generated/numpy.savez.html).
In NumPy 1.26.4, 2.3.5 and 2.5.5, the actual public writer and loader reproduce a namespace
collision without corrupt ZIP bytes or duplicate physical member names.

```python
import numpy as np
np.savez("fixture.npz", **{
    "weight": np.array([11]),
    "weight.npy": np.array([22]),
})
with np.load("fixture.npz", allow_pickle=False) as bundle:
    print(bundle.files)                    # ['weight', 'weight.npy']
    print(bundle["weight"].tolist())      # [11]
    print(bundle["weight.npy"].tolist())  # [11], not [22]
    print(bundle["weight.npy.npy"].tolist()) # [22] via full member name
```

The physical member payloads remain 11 and 22 when loaded separately.
The actual loader's raw full member lookup takes precedence over the
logical name from which the final .npy suffix was stripped. Reversing
keyword order and using savez_compressed exhibit the same conflict in
each of these tested versions. A separate ZIP containing two exact duplicate
weight.npy members returns the last payload, despite reporting two names.
That duplicate-member case was previously reported in [NumPy #20033](https://github.com/numpy/numpy/issues/20033); the distinct physical names produced by the native writer above are a separate case.

Run a conservative **namespace-only** preflight before reviewing arrays:

```sh
python -m examples.npz_namespace_review fixture.npz
python -m pip install numpy==2.3.5
python -m unittest discover -s tests -p test_npz_namespace_review.py -v
```

Exit 0: declared member namespace has no exact duplicates or logical/raw
alias conflicts under this policy. Exit 1: collision. Exit 2: unsupported
or unavailable archive. Only nonempty ordinary archives with .npy member
names, up to 256 GiB, 8192 members and 1024 characters per name, are
supported. The standard-library ZIP reader has a strict aggregate 8 MiB
read budget; an oversized directory fails before its requested read is
performed. The test covers ordinary output, forced ZIP64 metadata and a
native 65 MiB NumPy array. No array member is opened or decoded, pickle
executed, or file extracted; the ZIP end-record scan may read tail bytes.
An exit 0 does **not** establish valid NPY contents, shapes/dtypes,
expected membership, safe extraction or model functionality.

Prefer distinct names that cannot alias a full member name; validate
the expected key roster and values separately. The collision is an observation of three tested NumPy versions, not a universal claim across all versions. The same native test ran with each pinned wheel in isolation.
