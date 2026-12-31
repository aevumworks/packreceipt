# A cubic animation can keep key poses and duration but change its path

The [glTF spline definition](https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html#appendix-c-spline-interpolation) scales incoming and outgoing derivatives by each adjacent interval. A nonuniform key retime requires corresponding adjustment on **both sides** of an interior key if the approved spatial curve at equal segment progress is to remain unchanged.

This original synthetic three-key GLB moves key times `[0,1,3]` to `[0,2,3]`. All four variants share key poses and three-second duration, and Khronos glTF Validator 2.0.0-dev.3.10 reports zero errors on every variant. Actual GLTFLoader in Three.js 0.182.0 and 0.187.0 evaluates 34 samples per variant and version (272 samples). An independent de Casteljau Bézier reference supplies the approved path. Editing timestamps only changes 30/34 samples (maximum distance 1.060660 asset units), adjusting outgoing tangents only also changes 30/34 (1.085406); compensating both sides matches 34/34 in both native consumers. This is ordinary asset-delivery QA, not an upstream defect claim, viewer rendering claim or general animation equivalence. See [0.182.0 observations](gltf-cubic-0.182.0-observed.json) and [0.187.0 observations](gltf-cubic-0.187.0-observed.json).

```sh
python -B -m examples.gltf_cubic_translation_review approved.glb retimed.glb --require-approved-sha256 HEX --expected-times '[0,2,3]' --tolerance 0.000001
```

The independent receipt compares all four equivalent Bézier control points for each corresponding segment, not merely sampled positions. The target key times must be explicitly supplied by the caller, with the approved original GLB digest and componentwise absolute control-point tolerance, in asset units. Inputs are read-only, and no external resources are loaded. Exit 0 means matched under this contract, 1 means different, 2 means unsupported or invalid evidence. Scope: trusted small GLB2 files with one node named `animated`, no geometry or external resources, one packed FLOAT cubic VEC3 translation track, increasing times and complete key triplets. The key times in the argument must equal the decoded float32 times. No quaternion/scale/morph interpolation, nonlinear warp, speed/velocity continuity, other animation layers, or general glTF validity is implied. This source-tree receipt is a first narrow example, not yet the installed PackReceipt CLI.

For reproducibility, the hosted native workflow pins and checksums both Three.js packages and the validator, then runs the test script against each. It also rejects a wrong expected schedule and an unapproved source digest.

## Produce a candidate retime, then verify it independently

The separate source-tree converter now applies the adjacent old/new
interval ratio to each segment's outgoing and next incoming tangent.
It preserves all key positions and other admitted declarations, updates
the explicit time bounds, and updates output accessor extrema if present.
Required input: independently approved SHA-256, complete exact float32
target key schedule, and the same componentwise tolerance as the receipt.
Before emitting any bytes it re-parses the result and checks all Bézier
control points against the original. An overly small interval, unrepresentable
time, wrong source digest or rounding beyond the tolerance is refused.

Choose a **new** output filename (no shell redirection needed):

```sh
python -B -m examples.gltf_cubic_translation_retime approved.glb --require-approved-sha256 HEX --expected-times '[0,2,3]' --tolerance 0.000001 --out candidate.glb
python -B -m examples.gltf_cubic_translation_review approved.glb candidate.glb --require-approved-sha256 HEX --expected-times '[0,2,3]' --tolerance 0.000001
```

With `--out`, the converter stages complete validated bytes in the same
local directory, then installs a new name using a no-clobber hard link.
An existing destination or unsupported filesystem is refused; no existing
source or candidate is replaced. It reports the output digest, and removes
its temporary name. Without `--out`, it emits only binary stdout; never
redirect that stream to an existing or approved input file. This is not a
guarantee of crash durability or preservation of external filesystem state. Its supported scope is
the same single translation-only node and packed cubic track as above.
It is not a general scene editor and does not preserve velocity continuity
under nonuniform retiming. Source-tree native replay now requires the
converter's produced bytes to match the independently constructed compensated
GLB before that fixture's existing Three.js and Khronos Validator checks.
The separately authored timestamps-only and outgoing-only controls still fail.
