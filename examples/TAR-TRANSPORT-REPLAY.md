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

## Compare ordinary tar.gz members with an independent receipt

The source-only companion command now checks trusted, small gzip-compressed
TAR archives using the same independent path/size/SHA-256 contract:

```sh
python -m packreceipt scan approved --out approved.json
python -m examples.tar_manifest_review approved.json delivery.tar.gz --strip-prefix source
```

Use `--strip-prefix` only if the approved layout has exactly one known
outer directory; omit it if no mapping is needed. Exit 0 means all
parsed ordinary file members match; 1 reports missing, changed-size,
changed-digest or extra files; 2 means the review cannot be completed.
The source-only tool reads gzip into bounded memory (64 MiB compressed
and decompressed; 32 MiB per member; 10,000 parsed members). It refuses
ambiguous duplicate file identities, nonordinary members and path
conflicts. It reads approved member bytes without extracting to disk;
no empty-directory or mode acceptance, archive provenance, or security
scan is claimed. It relies on the standard TAR parser's member view,
not an assertion that every byte is a valid TAR record. Use trusted,
settled archives only, not arbitrary uploads.

### Actual independently downloaded source archive

The [BatchReceipt beta.2 GitHub source tar.gz](https://github.com/aevumworks/batchreceipt/archive/refs/tags/v0.1.0-beta.2.tar.gz)
was downloaded independently from its pinned local Git checkout
`f6d3417c9d0002b6621a5450b5d01d4043ddb0cc` (the same approved commit used in
our ZIP experiment). `examples.git_tree_zip_review.tree_manifest` built
the reference directly from Git blobs, not from the received tar.gz.
With explicit root `batchreceipt-0.1.0-beta.2`, all 114 parsed ordinary
file members match all 114 independently approved paths, sizes and
SHA-256 values. The observed compressed download was 131,882 bytes,
SHA-256 `e97a651c4905cce69a2d6f382ca62ff5a3ad8ca0540707a4ebe776e8b366d476`.
GitHub may repackage it in future while preserving member bytes.

The actual local review tests cover complete/missing/changed/extra
ordinary files and repeat the three gzip transport wrappers on a native
Git archive. They also distinguish gzip EOF failure from a matched archive.

```sh
python -m unittest discover -s tests -p test_tar_manifest_review.py -v
```

### Optional single-archive termination contract

Two otherwise valid TAR streams concatenated into one gzip payload can
have different member views in different reader modes. In a synthetic
Linux experiment (CPython 3.12.16, GNU tar 1.35), the initial archive
contained only `notes.txt` and the second only `extra.txt`. The ordinary
Python review and GNU `tar -tzf` both reported only the first member;
GNU `tar --ignore-zeros -tzf` listed both. Both native GNU commands exited 0.

For deliveries whose contract specifically requires one ordinary TAR
ending with the customary two zero blocks and only zero block padding:

```sh
python -m examples.tar_manifest_review approved.json delivery.tar.gz --require-zero-trailer
```

This optional check rejects missing end blocks, a second concatenated TAR
and nonzero or incomplete-block trailing data with exit 2. Standard
zero-padded Python TARs, a minimal two-block terminator and actual native
Git source TARs pass. Existing default parsed-member behavior remains
unchanged. This is a contractual termination check, not a comprehensive
TAR conformance or security validator; no extraction is performed.

## Require an independently approved executable path

A transfer can retain every ordinary file byte yet lose executable
metadata. A native Git replay made two commits with identical
`run.sh` blob bytes and only a change from executable to nonexecutable
in the Git index. Actual Git ZIP and tar.gz exports, with the same
explicit root prefix, both matched the unqualified content receipt.
The owner execute bit was present in both good archives and absent in
both changed archives.

```sh
python -m examples.tar_manifest_review approved.json source.tar.gz --strip-prefix delivery --require-executable run.sh
python -m examples.zip_manifest_review approved.json source.zip --strip-prefix delivery --require-executable run.sh
```

Both checks matched the good archive (exit 0) and flagged
`executable_metadata_missing` for the changed archive (exit 1), while
still hashing the file successfully. Unknown approved paths exit 2.
Repeat the flag for multiple independent required paths. The ZIP check
requires explicit Unix regular-file mode metadata; TAR checks its stored
regular-file owner execute bit. This is not an execution test or a promise
that a destination filesystem or extraction tool will apply the mode.
No extracted file is executed; default content-only checks are unchanged.

Reproduce using native Git and Python, with no archive extraction:

```sh
python -m unittest discover -s tests -p test_archive_executable_receipt.py -v
```
