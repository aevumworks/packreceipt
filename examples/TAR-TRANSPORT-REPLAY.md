# Transport hash versus approved source files

A gzip checksum identifies the particular delivered compressed byte stream.
A different gzip checksum does not necessarily mean a different source tree.
Keep the transport checksum when exact downloaded bytes are contractual;
keep an independent member receipt when the approved file contents matter.
Neither substitutes for the other.

## Actual pinned source replay

On Git 2.56.1 and CPython 3.12.16, a native `git archive --format=tar`
of PackReceipt commit
[`ae4299f90b9c99b099b3351cbfdc9de058b08c19`](https://github.com/aevumworks/packreceipt/tree/ae4299f90b9c99b099b3351cbfdc9de058b08c19)
produced a 389,120-byte tar stream. The independent Git blob receipt
contained 71 ordinary files totaling 326,352 bytes. Python's `gzip.compress`
wrapped those same tar bytes in three ways:

| Compression level / mtime | Transport bytes | SHA-256 prefix | Members matching pinned blobs |
| --- | ---: | --- | ---: |
| 1 / 0 | 154,739 | e5435fe5c71f | 71/71 |
| 9 / 0 | 138,398 | c15d01aa4b01 | 71/71 |
| 9 / 100 | 138,398 | 49dfc296d294 | 71/71 |

All three gzip streams decompressed successfully into **exactly the same
original tar bytes**. Every ordinary member path, byte count and SHA-256
matched the independently enumerated pinned Git blobs. The second and
third transports even had identical lengths despite different digests.
Compression metadata and implementation versions can change transport
hashes; these hashes are observations rather than required outputs.

Run the small independent fixture from the repository source:

```sh
python -m unittest discover -s tests -p test_git_tar_transport_replay.py -v
```

The fixture constructs a disposable two-file Git repository, creates the
native tar once, and tests a different compression level and timestamp.
It uses only self-generated tiny archives, never extracts files to disk,
and does not add an end-user tar validator. A byte mismatch in the
original delivery receipt is still a mismatch; the experiment explains
why a separate source-content contract can be useful. It does not inspect
arbitrary third-party archives, approve metadata differences, establish
provenance, or check extraction behavior.
