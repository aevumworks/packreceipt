# Verify the advertised OCI platform against the referenced image config

An index digest can be correct while its requested platform and the image
config disagree. `oci-platform-review` follows each direct runnable manifest's
config descriptor and checks both digest and byte size, then independently
compares OS, architecture and any advertised variant. This follows the
[OCI image index](https://github.com/opencontainers/image-spec/blob/v1.1.1/image-index.md)
and [image config](https://github.com/opencontainers/image-spec/blob/v1.1.1/config.md)
metadata declarations. It also supports Docker v2 manifest-list metadata.

```sh
python -S -B -m packreceipt oci-platform-review metadata/index.json metadata --require-index-digest sha256:HEX
```

Place the index and each referenced direct image manifest and config JSON in a
trusted local directory, naming each blob `<64 hex digest>.json`. The expected
index digest is supplied independently. Do not use this command as a container
execution/security guarantee; it does not download or parse layers, verify
signatures, nested indexes, OS features/version or the actual binary ISA.
An explicitly advertised variant missing from config is `variant_unproven`,
not a claim of invalid conformance. Explicit Docker attestation descriptors
marked `unknown/unknown` are counted separately and not inspected. A valid
hash alone is not evidence of the requested platform. Exit 0 all runnable
metadata matched, 1 mismatch/unproven, 2 malformed/missing/unpinned metadata.

## Actual public image case

On 2026-12-29, we fetched the Docker Official Image `library/alpine:3.22`
index, SHA-256 `49340b346798875b5592e5d420241f2f9cfba5f47e62ebb1446a1b34734e898f`,
and fetched only the eight content-addressed runnable image manifests and
eight configs. Their descriptor digests and sizes matched; all eight platforms
matched (amd64, arm/v6, arm/v7, arm64/v8, 386, ppc64le, riscv64, s390x).
Eight attestation records were excluded, no image layers or binaries fetched.
The [recorded receipt](oci-platform/alpine-observed.json) can be reproduced using
the optional fixed-digest [anonymous public metadata fetcher](oci-platform/fetch_alpine_metadata.py):

```sh
python -S -B examples/oci-platform/fetch_alpine_metadata.py metadata
python -S -B -m packreceipt oci-platform-review metadata/index.json metadata --require-index-digest sha256:49340b346798875b5592e5d420241f2f9cfba5f47e62ebb1446a1b34734e898f
python -S -B -m unittest discover -s tests -p test_oci_platform_review.py -v
```

Synthetic independently hashed mismatches show the digest chain can be exact
but the config architecture or variant wrong. The command distinguishes that
from missing variant evidence and excludes attestation objects explicitly.

## Verify a selected manifest's actual layer transport and uncompressed identity

The `oci-layer-review` command is an independent, bounded follow-up. It pins
one image manifest, validates its config bytes, then independently hashes each
layer's exact transport bytes and its decompressed stream against the ordered
`rootfs.diff_ids`. It supports ordinary gzip and raw OCI TAR streams (no
zstd or nondistributable layers), at most 64 layers, 64 MiB compressed and
256 MiB expanded per layer, 512 MiB total in each domain. It does not parse
or extract TAR, execute an image, verify signatures, or establish platform
compatibility/security. Exit 1 means valid transport but wrong DiffID; 2
means incomplete, malformed, unsupported or unpinned bytes.

The same public Alpine index's linux/amd64 manifest was pinned to
`sha256:9db2934886712d877c932e07249c75a59e6ca27adfbccc05261987a17bef2d63`.
One actual public layer (3,794,375 compressed bytes) expanded to 8,587,264
bytes and matched its config DiffID; independent system `gzip -dc | sha256sum`
returned the identical digest. No TAR extraction or image execution.

```sh
python -S -B examples/oci-platform/fetch_alpine_metadata.py metadata
python -S -B examples/oci-platform/fetch_alpine_layer.py layers
python -S -B -m packreceipt oci-layer-review metadata/9db2934886712d877c932e07249c75a59e6ca27adfbccc05261987a17bef2d63.json metadata layers --require-manifest-digest sha256:9db2934886712d877c932e07249c75a59e6ca27adfbccc05261987a17bef2d63
python -S -B -m unittest discover -s tests -p test_oci_layer_review.py -v
```

The optional anonymous fetcher retrieves only this one fixed public layer;
[recorded receipt](oci-platform/alpine-amd64-layer-observed.json). Synthetic
ordered DiffIDs swapped across valid transport layers are rejected; different
valid gzip headers encoding the same TAR bytes produce unequal transport
digests but equivalent DiffIDs. The distinction follows the OCI image-spec
[DiffID definition](https://github.com/opencontainers/image-spec/blob/v1.1.1/config.md#layer-diffid).
