# Verify the direct external resources of one approved glTF

A successful importer and unchanged model JSON do not establish that the
recipient has the approved geometry and textures. The [glTF 2.0 format
specification](https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html)
permits JSON documents with separately delivered buffers and images.

The native replay creates an original three-vertex textured triangle with
two relative, percent-encoded resource names. In Blender 4.3.2, the
import operation finished for four variants; only the complete variant
matched its independently approved resources.

| Delivered package | Native Blender import status | Observed data | Receipt |
| --- | --- | --- | --- |
| Complete | FINISHED | 3 vertices, blue 2×2 image | match |
| Missing image | FINISHED | 3 vertices, image 0×0/no data | missing |
| Replaced image | FINISHED | 3 vertices, red 2×2 image | changed |
| Missing buffer | RuntimeError | import did not finish | missing |
| Replaced buffer | FINISHED | 3 vertices, first vertex moved | changed |

All five glTF JSON documents are byte-identical. The substitute geometry
buffer has the same byte length and the same extrema. The image and
geometry changes are authored controls, not importer defects. Native
observations are [recorded here](gltf-resource-observed.json); no render
or visual equivalence claim is made. In particular a FINISHED status
does not imply the image's data exists.

Reproduce the receipt with only Python, or optionally repeat the real
import with your installed Blender (only original temporary fixtures):

```sh
python -S -B -m examples.gltf_resource_replay
python -S -B -m examples.gltf_resource_replay --blender blender
python -S -B -m unittest discover -s tests -p test_gltf_resource_manifest_review.py -v
```

## Verify your own settled delivery

Source-tree command, not included in the fixed older portable release:

```sh
python -m packreceipt scan approved --out approved.json
python -c "import hashlib; print(hashlib.sha256(open('approved.json','rb').read()).hexdigest())"
python -m packreceipt scan received --out received.json
python -m examples.gltf_resource_manifest_review approved/models/scene.gltf models/scene.gltf approved.json received.json --approved-manifest-sha256 <approved-digest>
```

Keep manifests outside the scanned directories. Preserve the approval
digest independently and do not regenerate approval from received data.
The review reads the trusted approved JSON, binds it to the pinned
manifest, and checks the model and direct resource entries for exact size
and SHA-256 in the receiver manifest. It never opens or fetches a URI.
Exit 0 means selected entries match; 1 means missing/changed; 2 means
unavailable or unsupported, with no verdict. Other files are not checked.

## Narrow scope

- Core glTF 2.0 UTF-8 JSON, up to 1 MiB and 64 nested levels.
  Reject duplicate decoded JSON keys and extension declaration keys
  anywhere (conservatively, even in extras); binary GLB requires the explicit opt-in below.
- Direct local buffer/image URI paths below the model directory.
  Percent-encoded spaces and UTF-8 are supported. Parent traversal,
  absolute/scheme URLs, encoded separators, query/fragment, and
  ambiguous or invalid encodings are refused. No network requests.
- Recognized internal data-URI and image bufferView declarations are
  counted, not decoded or schema-validated. All declared external
  buffers/images are included, even unused ones; at least one is needed.
- This does not validate accessor spans, references, geometry, textures,
  shader behavior, extensions, renderer output, path portability or
  resource correctness. It is not a complete glTF validator or sanitizer.
- A fresh receiver scan of a trusted quiet folder is required; a fabricated
  receiver manifest or an already-wrong approval cannot be authenticated
  by the selected-entry comparison.

## Binary glTF can still depend on external images

A .glb is not necessarily self-contained. The same
[glTF 2.0 binary layout](https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html#binary-gltf-file-format-specification)
explicitly allows external resources. The optional binary replay embeds
the triangle buffer in the BIN chunk while retaining its external PNG.
All four actual Blender 4.3.2 imports finish; the independently
approved two-file delivery accepts only the first.

| Delivery | Blender import | Receipt |
| --- | --- | --- |
| Complete GLB + blue PNG | FINISHED, blue image | match |
| Exact same GLB, image absent | FINISHED, unloaded 0×0 image | missing external path |
| Exact same GLB, red PNG | FINISHED, red image | changed external path |
| Same-length GLB, BIN vertex changed | FINISHED, moved vertex | changed container |

The [recorded native report](glb-resource-observed.json) is reproducible
with `python -S -B -m examples.gltf_resource_replay --glb --blender blender`.
Without Blender, omit `--blender blender` to test only the actual receipt.
The four focused tests also exercise a >2 MiB container with a bounded
reader; changing the BIN without changing JSON changes the full hash.

Use the same manifest workflow with an explicit `--glb` flag:

```sh
python -m examples.gltf_resource_manifest_review approved/models/scene.glb models/scene.glb approved.json received.json --approved-manifest-sha256 <approved-digest> --glb
```

This opt-in mode reads a maximum 256 MiB GLB version-2 container, with a
first aligned JSON chunk (1 MiB maximum) and optional final aligned BIN
chunk. Unknown/extra chunks are deliberately unavailable rather than
interpreted, even where a general glTF client could ignore them. A BIN
chunk must correspond to the first URI-less buffer and its declared
length within three bytes of padding. The approved container SHA-256 is
computed from **all** bytes while retaining only the JSON chunk and
reading the BIN in 1 MiB blocks. No geometry decode or rendering, no
padding-content validation, no full glTF validity claim. The other
direct-resource restrictions remain, including at least one external
resource; fully embedded-only assets can use the ordinary whole-file
PackReceipt verification.

## Independent public asset replay: Khronos Box Textured

We also checked actual public sample-asset bytes, not only our synthetic
triangle. Source: [Khronos glTF Sample Assets, Box Textured, pinned revision](https://github.com/KhronosGroup/glTF-Sample-Assets/tree/6927e3f720516e33929f0361d564a2c075f4b3d2/Models/BoxTextured),
Cesium (2017), [CC BY 4.0 with logos/trademarks excluded](https://github.com/KhronosGroup/glTF-Sample-Assets/blob/6927e3f720516e33929f0361d564a2c075f4b3d2/Models/BoxTextured/LICENSE.md).
No original model, image, geometry or logo is redistributed in this
repository. The replay retains only file hashes, resource statuses,
native import counts and image availability; the substitute image is
an original solid blue test PNG.

Retrieve the following four **pinned** files from that source directory,
preserving their paths (do not download the entire asset repository):

| Relative file | Bytes |
| --- | ---: |
| glTF/BoxTextured.gltf | 3,695 |
| glTF/BoxTextured0.bin | 840 |
| glTF/CesiumLogoFlat.png | 3,750 |
| glTF-Binary/BoxTextured.glb | 5,956 |

The [offline replay](public_box_resource_replay.py) verifies all four
exact SHA-256 and size pins before making temporary controls; the input
files are not modified. In the recorded Blender 4.3.2 runs:

| External-package delivery | Native import | Receipt |
| --- | --- | --- |
| Original files | FINISHED, 24 vertices/12 faces, 256×256 image | match |
| Missing PNG | FINISHED, same counts, image has no data | missing |
| Substituted PNG | FINISHED, same counts, 2×2 image | changed |
| Missing binary buffer | RuntimeError | missing |
| One-byte corruption, same buffer size | FINISHED, same counts | changed |

The last case is deliberately corrupted test data, not another upstream
asset or proof of any particular visible deformation. The released
fully embedded GLB imports with 24 vertices/12 faces and a 256×256 image.
Direct-linked review is correctly unavailable for that control, and
whole-file PackReceipt comparison matches. These are observations on
one pinned public sample, not conclusions about all customer models.

```sh
python -S -B -m examples.public_box_resource_replay /path/to/BoxTextured
python -S -B -m examples.public_box_resource_replay /path/to/BoxTextured --blender blender
```

The [recorded report](public-box-resource-observed.json) uses actual
pinned source bytes. Hosted CI tests the replay's pin and case logic
on original synthetic control files without Blender or third-party
downloads; the public asset and Blender observations are local.
