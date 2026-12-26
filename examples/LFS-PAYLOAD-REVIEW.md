# A valid Git LFS pointer is not the delivered payload

GitHub's [archive documentation](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/managing-repository-settings/managing-git-lfs-objects-in-archives-of-your-repository)
explains that source archives normally include LFS pointer files
rather than the referenced objects, unless the repository is configured
to include eligible LFS objects. A file called `asset.bin` can be
present and still not contain the intended binary.

Given one **trusted, canonical** Git LFS v1 pointer and its purported
local payload, the review uses the pointer's declared SHA-256 object ID
and byte count as the expected identity:

```sh
python -m examples.lfs_payload_review approved.pointer received/asset.bin
```

Exit 0 means the received bytes match both criteria. Exit 1 means
missing, unhydrated pointer, different pointer, size mismatch or digest
mismatch. Exit 2 means the expected pointer or file could not be safely
reviewed. Output includes status and sizes, not file contents or hashes.
An actual payload that happens to resemble pointer syntax is accepted
if it matches the approved digest and size first.

The parser deliberately supports only canonical three-line LF-terminated
v1 SHA-256 pointers (up to 1024 bytes, nonnegative signed-64-bit size).
Extended or noncanonical pointers are not accepted as approved inputs.
The reviewer is read-only, rejects linked/special paths and reads only
the two explicit regular files on a stable trusted filesystem. It does
not download LFS content, change repository settings, trust a pointer
merely because it is in a source archive, or guarantee model or media
semantics.

## Actual offline archive replay

Git 2.56.1 and Git LFS 3.6.1 were used in an isolated local repository.
A synthetic 4096-byte binary was tracked by LFS and committed without
a remote. The actual Git-generated pointer passed
`git lfs pointer --check --strict`; `git archive HEAD` contained a
129-byte pointer at the original filename. Its object ID matched the
SHA-256 of the 4096-byte working copy.

| Candidate | Observed bytes | Review |
| --- | ---: | --- |
| Correct synthetic asset | 4096 | match |
| Source archive's pointer | 129 | unhydrated_pointer |
| Different same-size payload | 4096 | digest_mismatch |

This is a local Git/LFS replay, not a test of a particular GitHub
repository's settings or remote LFS server. No LFS objects were fetched
or uploaded. The checker and optional actual Git LFS pointer generator
are exercised in:

```sh
python -m unittest discover -s tests -p test_lfs_payload_review.py -v
```

## Accept known payload bytes before freezing a transfer

The optional [BatchReceipt known-byte gate](https://github.com/aevumworks/batchreceipt/blob/10ded3d3fd1faeac97030244428df66e932e62cf/README.md#optional-known-byte-identity-development-source)
can use the trusted pointer's SHA-256 OID to verify a local batch
materialization. Keep the two responsibilities distinct: independently
approved expected identity before acceptance, then freeze and verify the
accepted package after transfer.

With native Git LFS 3.6.1, we generated and strictly validated a
canonical pointer from an authored 4,096-byte payload (129-byte pointer).
The OID independently matched the original bytes. Three local benign
copy commands all exited zero:

| Candidate staged at the intended filename | Presence gate | Known-byte gate | LFS payload review |
| --- | --- | --- | --- |
| Native Git LFS pointer | 0 | 1 | unhydrated_pointer |
| Wrong 4,096-byte payload | 0 | 1 | digest_mismatch |
| Correct 4,096-byte payload | 0 | 0 | match |

Only the successful known-byte case was frozen by PackReceipt. A
byte-identical copy of it verified with exit 0; replacing the received
copy with the wrong same-size payload verified with exit 1. The original
accepted stage remained untouched.

For the optional replay, provide a clean checkout of exactly
`10ded3d3fd1faeac97030244428df66e932e62cf` of
[aevumworks/batchreceipt](https://github.com/aevumworks/batchreceipt).
This is development source, not a feature in the released beta.2 package.

```sh
python -B -m examples.lfs_batch_handoff --batch-checkout ../batchreceipt
```

The replay requires Git LFS and Python, not a live LFS server. It
does not fetch, hydrate or upload real LFS objects, edit configuration,
or authorize a retry. This independent integration uses only synthetic
files and the actual local tools; it does not test GitHub archive settings
or establish the authenticity of an untrusted pointer.
