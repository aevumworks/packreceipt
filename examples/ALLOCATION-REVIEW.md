# Byte-identical delivery, different reported file allocation

A virtual disk, scientific scratch array or other sparse file can be
small on disk even when its logical length is large. Compressed archive
size and a passing content receipt do not establish recipient allocation.

The source-only Linux review accepts explicit per-file budgets:

```json
[{"path":"data.bin","max_allocated_bytes":131072}]
```

```sh
python -m examples.allocation_review extracted contract.json
```

Exit 0 means all declared files fit the budget; 1 means missing or
over budget; 2 means invalid or unavailable. Uses Linux `st_blocks * 512`
as reported by the local filesystem. It rejects linked paths, nonordinary
files, duplicate contract keys and duplicate paths. No payload bytes are
read and no files are modified. Use only settled, trusted directories.
This is not a disk free-space predictor, storage billing measure,
physical-sparsity certificate, or shared-extent accounting; report values
may differ on compressed, remote, deduplicated or copy-on-write filesystems.
Do not sum these rows to claim unique physical storage.

## Native replay

On local Linux, GNU tar 1.35 and CPython 3.12.16, an 8 MiB synthetic
file contains four bytes at each end and an intervening hole.
Both archives are small; both decoded files have the same SHA-256
(`6f7fedb39c9df480bcc9224d205b21a6a60b8cc33f80be15643ac7d6a7fd15a3`)
and both extracted folders pass ordinary PackReceipt byte verification.

| Source or extracted file | Logical bytes | Reported allocated bytes | 128 KiB budget |
| --- | ---: | ---: | --- |
| Original | 8,388,608 | 8,192 | pass |
| GNU tar --sparse | 8,388,608 | 8,192 | pass |
| Python ZIP_DEFLATED | 8,388,608 | 8,388,608 | fail |

The actual archive lengths were 10,240 and 8,285 bytes respectively.
In this environment the smaller compressed ZIP led to a **1,024×**
increase in reported allocation versus the sparse TAR extraction.
The observed comparison does not establish what other extraction
implementations or filesystems do.

```sh
python -m unittest discover -s tests -p test_allocation_review.py -v
```

The native test explicitly skips unsupported environments rather than
assuming the same physical allocation on every filesystem.
