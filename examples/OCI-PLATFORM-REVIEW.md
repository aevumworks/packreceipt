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
