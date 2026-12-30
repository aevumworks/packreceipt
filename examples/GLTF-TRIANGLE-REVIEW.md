# Same GLB binary and counts, different indexed positions

The [glTF 2.0 specification](https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html) defines indexed primitives and accessor offsets. The native Three.js 0.182.0 replay uses one fictional square and identical BIN bytes in four self-contained GLBs. An incorrect position reordering without index remapping and an index winding change preserve all four vertices, two triangles, and axis-aligned bounds, but change the ordered local position sequence. A consistent vertex/index reindex preserves the sequence. The independent Python receipt agrees with the actual native loader in all four cases. A second native fixture uses identical BIN bytes for packed and interleaved vertex positions; selecting an incorrect 12-byte offset within the 24-byte stride preserves counts and bounds but changes the triangle sequence. All three additional layouts agree with the independent receipt.

```sh
python -B -m packreceipt gltf-triangle-review approved.glb received.glb
# Optional separate approval of the reference file (replace with its actual SHA-256):
# python -B -m packreceipt gltf-triangle-review approved.glb received.glb --require-approved-sha256 <64-hex-digest>
node examples/gltf_triangle_replay.mjs /path/to/pinned/three/package
```

The same command is included in locally built Python zipapps and wheels; no runtime dependency. The optional pin checks the exact independently approved reference bytes before inspecting. Both file SHA-256 values are reported. Exit 0 means identical exact ordered float32 positions along the indexed triangle sequence, 1 difference, 2 unavailable. The narrow GLB2 scope requires one embedded buffer, one identity node/mesh/triangle primitive, packed or explicitly strided FLOAT VEC3 POSITION and tightly packed unsigned indices. No external URI, extensions, materials, transforms, sparse data or other vertex attributes; no renderer or import of user code. A match does not prove normals/colors, appearance, topology equivalence independent of triangle order, or full asset identity. See [observations](gltf-triangle-observed.json).

## Default morph pose is a separate acceptance boundary

`packreceipt gltf-triangle-review approved.glb received.glb --default-morph-pose`
adds an explicit opt-in to compare the evaluated default ordered local position sequence,
rounded to float32. The legacy mode still refuses morph declarations.

In an original indexed quadrilateral, both relative displacement targets and all base
geometry are byte-identical in seven GLBs. Three.js r182's actual GLTFLoader and
Mesh.getVertexPosition show that changing default mesh weights or overriding them
on the node changes which vertex rises while the posed bounds remain identical.
Consistent target reorder and a compensating node override preserve the pose.
The seven native comparisons agree with the CLI; [observations](gltf-morph-pose-observed.json)
include exact base and posed digests. An additional 49 native weight combinations
include negative and non-binary decimal weights, overlapping target deltas, and 38
poses with nontrivial float32 rounding; all match an independently baked no-target
GLB. The source, zipapp and actually installed wheel also agree on 18 commands
across six cases including the baked pose, incorrect override, wrong pin and legacy
refusal. Use the original approved GLB hash to bind input.

Scope: one identity node and one indexed triangle primitive, at most 16 POSITION-only
relative targets on embedded non-sparse FLOAT VEC3 accessors; finite weights from -4 to 4,
default node weights overriding mesh weights, absent weights zero. This compares only
the default CPU local position projection quantized to float32, not animation, skinning,
normals, shader rounding, other morph states, materials or rendering. Unsupported
declarations are unavailable, not silently accepted.

### Ordered position hashing performance

Once the finite FLOAT VEC3 positions have been validated, the exact
little-endian 12-byte position is sampled directly for each index. The
digest consumes bounded chunks instead of unpacking/repacking each
position. Stride padding is excluded; signed zeros and subnormal bits
are preserved. Explicit morph poses still undergo the existing float32
evaluation and validation before hashing.

Local CPython 3.12 control, 100,000 vertices and 300,000 (repeated and
shuffled) indices: complete receipts equal to 8a43aac. Median of three
full inspection runs was 306→183 ms for packed positions and 349→228 ms
for stride 24. This measures local GLB receipt inspection, not rendering
or a change to the geometry contract. A separate float unpack/repack
oracle covers finite extreme values, signed zero, subnormals, all
three supported index widths, stride 12/24, chunk boundaries and late
out-of-range indices.
