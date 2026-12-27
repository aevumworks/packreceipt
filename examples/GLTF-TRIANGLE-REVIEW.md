# Same GLB binary and counts, different indexed positions

The [glTF 2.0 specification](https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html) defines indexed primitives and accessor offsets. The native Three.js 0.182.0 replay uses one fictional square and identical BIN bytes in four self-contained GLBs. An incorrect position reordering without index remapping and an index winding change preserve all four vertices, two triangles, and axis-aligned bounds, but change the ordered local position sequence. A consistent vertex/index reindex preserves the sequence. The independent Python receipt agrees with the actual native loader in all four cases.

```sh
python -B -m scripts.gltf_triangle_review approved.glb received.glb
node examples/gltf_triangle_replay.mjs /path/to/pinned/three/package
```

Exit 0 means identical exact ordered float32 positions along the indexed triangle sequence, 1 difference, 2 unavailable. The narrow GLB2 scope requires one embedded buffer, one identity node/mesh/triangle primitive, tightly packed FLOAT VEC3 POSITION and unsigned indices. No external URI, extensions, materials, transforms, sparse or interleaved data; no renderer or import of user code. A match does not prove normals/colors, appearance, topology equivalence independent of triangle order, or full asset identity. See [observations](gltf-triangle-observed.json).
