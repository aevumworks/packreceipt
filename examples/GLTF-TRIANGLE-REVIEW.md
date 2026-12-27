# Same GLB binary and counts, different indexed positions

The [glTF 2.0 specification](https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html) defines indexed primitives and accessor offsets. The native Three.js 0.182.0 replay uses one fictional square and identical BIN bytes in four self-contained GLBs. An incorrect position reordering without index remapping and an index winding change preserve all four vertices, two triangles, and axis-aligned bounds, but change the ordered local position sequence. A consistent vertex/index reindex preserves the sequence. The independent Python receipt agrees with the actual native loader in all four cases. A second native fixture uses identical BIN bytes for packed and interleaved vertex positions; selecting an incorrect 12-byte offset within the 24-byte stride preserves counts and bounds but changes the triangle sequence. All three additional layouts agree with the independent receipt.

```sh
python -B -m packreceipt gltf-triangle-review approved.glb received.glb
# Optional separate approval of the reference file (replace with its actual SHA-256):
# python -B -m packreceipt gltf-triangle-review approved.glb received.glb --require-approved-sha256 <64-hex-digest>
node examples/gltf_triangle_replay.mjs /path/to/pinned/three/package
```

The same command is included in locally built Python zipapps and wheels; no runtime dependency. The optional pin checks the exact independently approved reference bytes before inspecting. Both file SHA-256 values are reported. Exit 0 means identical exact ordered float32 positions along the indexed triangle sequence, 1 difference, 2 unavailable. The narrow GLB2 scope requires one embedded buffer, one identity node/mesh/triangle primitive, packed or explicitly strided FLOAT VEC3 POSITION and tightly packed unsigned indices. No external URI, extensions, materials, transforms, sparse data or other vertex attributes; no renderer or import of user code. A match does not prove normals/colors, appearance, topology equivalence independent of triangle order, or full asset identity. See [observations](gltf-triangle-observed.json).
