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

## Verify one ordinary final path across ordered layer removals

A chain of correct compressed digests and DiffIDs does not say whether
a selected file survives a higher layer. The separate `oci-path-review`
checks a pinned manifest/config and the exact layer bytes before
projecting one ordinary path. It applies regular empty whiteouts and
opaque-directory declarations to lower layers, then accepts a selected
ordinary replacement in the same layer regardless of TAR member order.
A nonordinary selected member or ancestor, duplicate relevant entries,
ambiguous paths or an unsupported declaration are refused. It deliberately
does not resolve symlinks, hardlinks, general TAR conformance, ownership,
xattrs, directory contents, image security, or all final filesystem semantics.
It does not extract or run an image.

For the pinned public Alpine amd64 layer above, `etc/alpine-release`
is seven bytes with SHA-256
`e758029138089636b1bf6186a6a3af9496489bb1509f9a125a5d29ac759f5898`
(also confirmed by a separate TAR member read). The actual `etc/os-release`
symlink is refused. Six local projections combine that unchanged actual
base with synthetic upper TAR layers: original and unrelated removal
retain the file, explicit whiteout and ancestor opacity remove it, and
two alternative member orders replace it with the same nine bytes.
These are controlled upper layers, not published Alpine images.

```sh
python -S -B -m packreceipt oci-path-review metadata/9db2934886712d877c932e07249c75a59e6ca27adfbccc05261987a17bef2d63.json metadata layers --require-manifest-digest sha256:9db2934886712d877c932e07249c75a59e6ca27adfbccc05261987a17bef2d63 --path etc/alpine-release --expect-sha256 e758029138089636b1bf6186a6a3af9496489bb1509f9a125a5d29ac759f5898
```

Use `--expect-absent` instead for an explicitly approved absence.
Exit 0 selected expectation matched, 1 mismatch, 2 incomplete or refused.
Trusted local settled layers only; at most 32 MiB uncompressed per layer,
128 MiB across layers, 20,000 TAR members per layer and 4 MiB selected file.

Reproduce the six independent upper-layer controls with the already
fetched fixed base bytes:

```sh
python -S -B examples/oci-platform/project_alpine_path.py layers/710f3da1112f360bed5d2908205aeee86b9d04ecd471354cf7049a2f0bdb5c72.blob
```

## A successful digest-preserving copy can still omit platforms

`oci-layout-delivery-review` checks local OCI image-layout references
with an independently pinned source selected-reference digest. Choose
`--all` for the exact selected source descriptor and ordered reachable
manifest roster, or `--only-manifest sha256:HEX` for one explicitly approved
child. A file present in the blob store but unreachable from the selected
reference is not evidence of delivery. Each reachable manifest, config and
compressed layer is checked by exact digest and size. The scope is direct
ordinary OCI image manifests with explicit platform declarations, not nested
indexes/attestations, uncompressed DiffIDs, signatures, runtime behavior or
unrelated blob garbage. No image runs or registry writes.

Actual Debian Skopeo 1.18.0, using two tiny fictional local OCI layouts,
returned exit 0 both with system-platform copy (explicit linux/amd64) and
with `--all`, each using `--preserve-digests`. The system copy retained the
exact amd64 manifest digest but omitted arm64. The all-platform copy kept
the exact original image index and both manifests. The former passes the
declared single-manifest contract and fails the complete one; the latter
passes the complete contract and fails exact single-manifest scope. This
is intended Skopeo behavior, not an upstream defect; see
[the maintainer clarification](https://github.com/podman-container-tools/skopeo/issues/1720).

```sh
python -S -B -m packreceipt oci-layout-delivery-review approved-layout delivered-layout --ref fixture --require-source-digest sha256:HEX --all
python -S -B -m packreceipt oci-layout-delivery-review approved-layout delivered-layout --ref fixture --require-source-digest sha256:HEX --only-manifest sha256:APPROVED_CHILD_HEX
# Optional native local experiment, requires an installed Skopeo executable:
python -S -B examples/oci-platform/oci_layout_copy_replay.py --skopeo /path/to/skopeo
```

Exit 0 scoped match, 1 missing/extra/different selected delivery, 2 unavailable
or unsupported evidence. The experiment creates and uses only fictional
temporary local images with a test policy restricted to those images, not
a change to global trust settings. Bound: 256 direct metadata entries,
64 layers per manifest, 128 MiB total compressed bytes per layout.

### An exact complete copy can preserve a bad DiffID declaration

Opt in with `--verify-diffids` to additionally hash each selected
decompressed layer stream against its ordered config DiffID. An
independently constructed synthetic two-platform source had the correct
compressed ARM64 blob and all content-addressed metadata, but a deliberately
incorrect uncompressed digest in its config. Actual Skopeo 1.18.0 copied
the complete source with `--all --preserve-digests` and exit 0.
The transport-only receipt correctly accepted exact delivery; the
strict receipt rejected the copied incorrect DiffID and accepted the
separate correct control. This is not a Skopeo defect claim.
The optional native replay above now covers all three copies.
An explicit single-manifest check still makes no claim about its peers.
The additional decompression budget is 128 MiB per layout.
