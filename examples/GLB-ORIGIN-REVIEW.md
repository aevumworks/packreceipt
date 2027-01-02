# Same mesh identities, changed world origins

The actual Blender 4.3.2 glTF export experiment creates two cubes at x=2
and x=8, exports them with a flat and a compensating parent hierarchy,
then deliberately changes individual or parent translations. All five
GLBs retain the same two mesh-node names.

| Variant | Expected origin receipt |
| --- | --- |
| Flat baseline | accept |
| One object shifted | refuse one changed origin |
| Compensating parent | accept |
| Parent shifted | refuse two changed origins |
| Parent rotated | unsupported, not evaluated |

This is a declared GLB origin contract, not a rendered-pixel or
geometry comparison. The narrow reader sums translations exactly as
declared decimal rationals, independent of parent grouping. Only
translation-only static scene nodes are accepted; declared matrix,
rotation, scale, skin, animation or node extension features are refused.
This does not establish mesh shape, scale, material, texture or
rendered placement in a viewer, and it is not a general glTF validator.

```sh
blender -b --factory-startup --python examples/blender_glb_origin_replay.py -- /path/to/new-demo-dir
python -I -S examples/glb_origin_review.py approved.json model.glb --approved-sha256 APPROVED_DIGEST
```

The approved manifest is independently established, e.g.
`{"left":[2,0,0],"right":[8,0,0]}`, in glTF coordinate convention and
units. Exit 0 exact declared origin match; 1 mismatch; 2 unsupported or
invalid evidence. [Actual CLI results](blender-glb-origins-observed.json).

## Replay the actual files without Blender

[Download the GLB delivery kit](glb-delivery-kit.zip), extract it and run
`python -I -S glb_delivery_demo.py`. All nine fixed Blender exports,
independently established manifests, source CLIs and expected results
are included. The runner verifies every file's SHA-256 and checks the
actual CLI results. Python 3.10+ is the only runtime dependency.
