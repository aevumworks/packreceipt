# GLB export scope: same count, wrong objects

A Blender viewport and a render can intentionally include different objects.
The actual Blender 4.3.2 glTF exporter offers `use_visible` and
`use_renderable` flags; both default to false. The fixture creates six
invented cubes with object and collection viewport/render flags.

All four native exports completed. The default exported six mesh nodes;
viewport-only and renderable-only each exported three distinct nodes;
intersection exported one. Against an independently declared renderable
roster, the viewport-only package omitted two nodes and introduced two
others even though its mesh-instance count was correct. This is expected
export filtering, not a Blender defect.

```sh
blender -b --factory-startup --python examples/blender_glb_visibility_replay.py -- /path/to/new-output-dir
python -I -S examples/glb_mesh_roster_review.py approved.json exported.glb --roster-sha256 APPROVED_DIGEST
```

The JSON approval is a list of unique mesh-node names. The receipt walks
only the explicit default scene, checks unique named mesh instances and
compares their names, independent of node index ordering. It refuses
ambiguous duplicate names, cycles and shared nodes. It does not validate
triangle geometry, texture resources, material appearance or rendering.
Input GLB cap 64 MiB; no file writing. Native replay generates only
original temporary demonstration cubes; do not use it in a live project.
[Actual observations](blender-glb-visibility-observed.json).
