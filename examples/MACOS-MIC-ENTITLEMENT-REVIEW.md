# Check shipped macOS microphone declarations, not only source configuration

[Linger issue #2063](https://github.com/simplexai-labs/linger/issues/2063) reports that the macOS 0.2.9 DMG microphone prompt does nothing, and suggests a previously fixed entitlement might be missing. We independently downloaded the official **arm64 app update TAR**, not the DMG, and matched its release-published SHA-256:

- [Official desktop-v0.2.9 release](https://github.com/simplexai-labs/linger/releases/tag/desktop-v0.2.9), exact asset `Linger-0.2.9-macos-arm64.app.tar.gz`, 378,616,697 bytes.
- SHA-256 `26d957561b544ad501a0921f63d1f02c0458419f663227080da8c98b45e827aa`.
- The [pinned release packaging source](https://github.com/simplexai-labs/linger/blob/baa163388559024af299922798d278209efe9f49/apps/desktop/packaging/mac/package.py#L656-L709) says the DMG and update archive are produced from the same already-signed, stapled app bundle. That source evidence motivated a subsequent independent DMG inspection below.

The [recorded native-file observations](linger-macos-mic-observed.json) show the main thin arm64 executable and all four Electron helper executables (normal, Renderer, GPU, Plugin) contain an XML entitlement with `com.apple.security.device.audio-input=true`, an embedded DER entitlement slot, and the primary CodeDirectory Hardened Runtime bit. The main Info.plist contains a nonempty `NSMicrophoneUsageDescription`; the helper plists do not contain that string. No claim is made about which helper must declare a purpose string.

This narrows the report: the missing-XML-entitlement hypothesis does **not** hold for the selected official update TAR executables. By itself the TAR observation does not establish whether the DMG matches, whether the XML and DER declarations express the same values, whether the code signature is cryptographically valid, or whether macOS TCC grants access. No Mac runtime, microphone, codesign, or notarization verification was available. The [pinned permission controller](https://github.com/simplexai-labs/linger/blob/baa163388559024af299922798d278209efe9f49/apps/desktop/src/main/system-permissions.ts#L135-L148) also contains the actual request call. The second-stage DMG replay below checks the release container; the next runtime diagnostic is the installed app's signature/TCC status and native request result, not blindly adding another entitlement. No upstream issue/PR modification is asserted.

## Reproduce the named metadata check

```sh
python examples/macos_mic_entitlement_review.py Linger-0.2.9-macos-arm64.app.tar.gz \
  --require-archive-sha256 26d957561b544ad501a0921f63d1f02c0458419f663227080da8c98b45e827aa \
  --bundle Linger.app \
  --bundle 'Linger.app/Contents/Frameworks/Linger Helper.app' \
  --bundle 'Linger.app/Contents/Frameworks/Linger Helper (Renderer).app' \
  --bundle 'Linger.app/Contents/Frameworks/Linger Helper (GPU).app' \
  --bundle 'Linger.app/Contents/Frameworks/Linger Helper (Plugin).app'
```

The dependency-free observational CLI opens only an independently pinned, trusted quiet TAR.GZ. It streams up to 512 MiB compressed/4 GiB declared expanded, at most 16 explicit bundle paths, 64 MiB selected metadata/executables, and never extracts or executes the app. It reads thin little-endian 64-bit Mach-O arm64/x86-64 selected main executable metadata via its Info.plist and LC_CODE_SIGNATURE. Slot 5 XML value, slot 7 presence and primary CodeDirectory runtime bit are independent observations. Exit 0 means evidence was read, not a microphone permission pass; exit 2 means evidence unavailable. Fat binaries, DER decoding, actual signatures, hardened-runtime validity, TCC behavior, path authorization, and hostile archives are out of scope. Retain the approved archive hash separately.

Two lightweight structural tests are run in ordinary CI (four synthetic flag combinations, truncated signature, actual TAR fixture, wrong pin). The 379 MB public replay is optional, not fetched on every CI run.

## Follow-up: the actual released DMG matches, for these ten members

The official 363,667,855-byte DMG was also downloaded and verified against the published SHA-256 `86a0a0e655bab3bc8021e4c34ec30b8d75ef7a3e69ea2f8565604a2cb0621c25`. Using the actual official 7-Zip 25.01 Linux x64 standalone reader, without mounting or running macOS software, the independent comparison found **10/10 exact**: each of the five selected executables and each corresponding Info.plist has matching byte length and SHA-256 in both official containers. Main executable SHA-256 `ed3c418d111fb0f34b139ab2645f81186573ebe111414c2ea0a58ba480b034f5`; main plist `b14b349ce729d173a4ea66648fb50d9f70a6b71cd545843911d20926a9f5acfa`. See the [full ten-member record](linger-macos-dmg-observed.json).

Thus the exact public DMG's selected executable bytes contain the same XML audio entitlement and primary runtime bit as the update TAR; the main purpose string is also identical. This rules out the missing-XML-entitlement hypothesis for those selected files in this exact published DMG; it does not rule out differences in other bundle resources, an installed/replaced binary, signature enforcement, TCC, DER semantics or actual microphone permission behavior.

Run this separate selected-member cross-container replay with the pinned official TAR and DMG and the extracted 7zz:

```sh
python examples/linger_macos_dmg_replay.py Linger-0.2.9-macos-arm64.app.tar.gz Linger-0.2.9-macos-arm64.dmg /path/to/7zz
```

Obtain `7z2501-linux-x64.tar.xz` from [the official 7-Zip 25.01 release](https://github.com/ip7z/7zip/releases/tag/25.01); published archive SHA-256 `4ca3b7c6f2f67866b92622818b58233dc70367be2f36b498eb0bdeaaa44b53f4`. The exact extracted 7zz binary SHA-256 is `a1860fdf0d6ec395e0e277e5222e9aa488747db4aa5c87d1ec879a0916ba0b2f`. The replay refuses any changed archive/reader digest, uses HFS ordinary-file metadata to choose exact paths, reads selected file bytes through stdout without unpacking the disk, and reports no code signature authenticity. Exit 0 selected matches, 1 selected difference, 2 evidence unavailable. Only trust settled pinned inputs. The optional release replay transfers ~742 MB; ordinary CI runs only lightweight structural tests.
