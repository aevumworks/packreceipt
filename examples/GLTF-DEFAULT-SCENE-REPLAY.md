# A complete model package can open the wrong scene

The [glTF 2.0 specification](https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html#scenes)
makes the default scene declaration optional. The native test constructs
an original silent, texture-free GLB with two anonymous meshes and identical
embedded BIN bytes across five arms: a triangle (3 position vertices, 3
indices) and a square (4 vertices, 6 indices).

Using the actual three.js r182 `GLTFLoader.parseAsync` in Node 24, both
scenes load every time, but the selected scene can be different.

| Arm | Explicit default? | Selected mesh signature | Fixture's explicit square-default contract |
|---|---|---|---|
| Baseline (index 1) | yes | 4 / 6 | match |
| Wrong default (index 0) | yes | 3 / 3 | different |
| Reverse scene list + adjust index | yes | 4 / 6 | match |
| Omit declaration | no | 3 / 3 | unverified |
| Omit after reordering | no | 4 / 6 | unverified |

The last arm happens to select the square in r182, but the source does not
declare that intention. The contract is specifically an explicitly declared
default square in the tiny fixture; an absent default need not be invalid
glTF. Mesh counts are not a universal identity check, and this is a native
loader object-selection result, not a rendered image or viewer claim.

Two independent actual PackReceipt transfers show the distinction. When the
wrong export is frozen as the sender's receipt and then copied without a
single changed byte, the exact byte check returns 0. A separate independently
retained receipt of the approved original rejects that same delivered file
(exit 1). This is expected byte receipt behavior, not a manifest bug. Check
the separately approved intended scene before freezing the delivery; keep
the existing exact JSON/BIN receipt strict when doing an exact delivery.

## Reproduce

Use Node 24 and Python 3.10+ from the trusted PackReceipt source directory.
Obtain the official three.js **0.182.0** package in your own clean temporary
folder (MIT-licensed tool, no original example assets copied):

```sh
npm pack three@0.182.0 --ignore-scripts
# verify the downloaded tarball's SHA-256:
# c3647e658e5a98b9aba0b16807e04bb5b8b163a4cc9b65e1e8e04cd6f211c650
tar -xzf three-0.182.0.tgz
```

Then run from the PackReceipt project root, pointing only to that trusted
extracted package:

```sh
node examples/gltf_default_scene_replay.mjs /path/to/package
python -B -m unittest discover -s tests -p test_gltf_default_scene_observation.py -v
```

The actual [retained native report](gltf-default-scene-observed.json)
includes selected and all mesh counts and the shared embedded BIN digest.
The test constructs all GLBs in a private temporary directory and runs
the ordinary local PackReceipt scan/verify commands. No real model is
modified, no textures or URIs are fetched by the loader, no audience views
are simulated, and no renderer or GPU is required. The optional CI native
replay validates the actual npm package digest and checks these same
observations. The [direct glTF and GLB resource receipt](GLTF-RESOURCE-MANIFEST-REVIEW.md)
remains a separate exact-byte tool; the [variant replay](GLTF-VARIANT-REPLAY.md)
examines another distinct selection contract.


## Independently reproduce with Khronos's public-domain MultipleScenes fixture

The official [MultipleScenes sample](https://github.com/KhronosGroup/glTF-Sample-Assets/tree/6927e3f720516e33929f0361d564a2c075f4b3d2/Models/MultipleScenes)
is CC0, with the square explicitly preferred. The separate optional actual
loader test checks the exact three files at that revision (1,913-byte JSON,
44-byte triangle buffer and 60-byte square buffer); no public sample files
are redistributed here. Both URI declarations and both independently
digest-pinned buffers remain identical in all five locally derived JSON arms.
The local loader URL modifier maps only the two expected filenames to data
URLs from already verified bytes, so the loader does not fetch remote
resources. A small Node ProgressEvent adapter supports the browser-origin
FileLoader progress callback; it does not change selection or mesh decoding.
All five actual selected/all-scene mesh counts and explicit-default verdicts
match the original-geometry experiment above. The source files are unchanged.

Obtain the three files from the [pinned glTF directory](https://github.com/KhronosGroup/glTF-Sample-Assets/tree/6927e3f720516e33929f0361d564a2c075f4b3d2/Models/MultipleScenes/glTF)
and use the same trusted r182 npm package:

```sh
node examples/gltf_public_default_scene_replay.mjs /path/to/three/package /path/to/MultipleScenes/glTF
```

The [independently retained external sample observation](gltf-public-default-scene-observed.json)
includes exact input SHA-256s, each loader-resolved URI set and selection.
This is another bounded native loader result, not a Khronos compliance
test, browser-rendered scene or general semantic identity tool. Core CI
checks the recorded expectations; the optional real public-sample load
was performed separately on the verified public files, not downloaded
by CI.
