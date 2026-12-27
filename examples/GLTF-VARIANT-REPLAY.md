# The default product preview can be correct while named swatches are reversed

Try the self-contained original triangle fixture:

```sh
python -S -B -m examples.gltf_variant_replay
python -S -B -m examples.gltf_variant_replay --blender blender
```

The second command generates three tiny original PNGs, imports each model in Blender,
selects every named variant via its native operator, reads the active base-color image
and its decoded solid pixel, and restores the default material. This is not a rendered
image comparison, a generic glTF extension parser, or an exporter bug report.

| Case | Default | midnight | beach | street | Named approval |
| --- | --- | --- | --- | --- | --- |
| Approved | blue | blue | yellow | green | match |
| Material mapping swapped | blue | blue | green | yellow | mismatch |
| Root indices reordered and mappings remapped | blue | blue | yellow | green | match |

All three imports finish, with the same geometry and resource declarations.
The [observed report](gltf-variant-observed.json) records the actual Blender 4.3.2
selection and reset results. The table is independently prescribed, not inferred
from the received model; the native replay checks image names and decoded colors.

A separate graph-only observation uses Shopify's CC BY 4.0 [Khronos
MaterialsVariantsShoe sample](https://github.com/KhronosGroup/glTF-Sample-Assets/tree/5bad5aaa0bbb5d0f9cdc934e626f27d0df1e79b8/Models/MaterialsVariantsShoe)
(pinned [JSON](https://github.com/KhronosGroup/glTF-Sample-Assets/blob/5bad5aaa0bbb5d0f9cdc934e626f27d0df1e79b8/Models/MaterialsVariantsShoe/glTF/MaterialsVariantsShoe.gltf),
blob bf6f17057c54c8487104b6c2c1e44b06d76ce8f0). Its one primitive resolves default
and midnight to diffuseMidnight.jpg, beach to diffuseBeach.jpg, street to
diffuseStreet.jpg. Swapping the beach/street mapping material indices reverses
the two names; consistently reindexing root variants and mappings does not.
Only the model JSON was inspected, not those texture pixels or a native import
of the shoe. No third-party assets are distributed. The native triangle is original.

This illustrates independent named-selection acceptance before freezing exact
delivery bytes. It does not loosen PackReceipt's scoped extension refusal or
prove complete model equivalence, lighting, appearance, or byte authenticity.
