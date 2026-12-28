# Check shipped macOS microphone declarations, not only source configuration

[Linger issue #2063](https://github.com/simplexai-labs/linger/issues/2063) reports that the macOS 0.2.9 DMG microphone prompt does nothing, and suggests a previously fixed entitlement might be missing. We independently downloaded the official **arm64 app update TAR**, not the DMG, and matched its release-published SHA-256:

- [Official desktop-v0.2.9 release](https://github.com/simplexai-labs/linger/releases/tag/desktop-v0.2.9), exact asset `Linger-0.2.9-macos-arm64.app.tar.gz`, 378,616,697 bytes.
- SHA-256 `26d957561b544ad501a0921f63d1f02c0458419f663227080da8c98b45e827aa`.
- The [pinned release packaging source](https://github.com/simplexai-labs/linger/blob/baa163388559024af299922798d278209efe9f49/apps/desktop/packaging/mac/package.py#L656-L709) says the DMG and update archive are produced from the same already-signed, stapled app bundle. That is source evidence, **not** an inspection of the actual DMG.

The [recorded native-file observations](linger-macos-mic-observed.json) show the main thin arm64 executable and all four Electron helper executables (normal, Renderer, GPU, Plugin) contain an XML entitlement with `com.apple.security.device.audio-input=true`, an embedded DER entitlement slot, and the primary CodeDirectory Hardened Runtime bit. The main Info.plist contains a nonempty `NSMicrophoneUsageDescription`; the helper plists do not contain that string. No claim is made about which helper must declare a purpose string.

This narrows the report: the missing-XML-entitlement hypothesis does **not** hold for the selected official update TAR executables. It does not prove that the DMG matches, that the DER declaration is equal, the code signature is cryptographically valid, or macOS TCC grants access. No Mac runtime, microphone, codesign, or notarization verification was available. The [pinned permission controller](https://github.com/simplexai-labs/linger/blob/baa163388559024af299922798d278209efe9f49/apps/desktop/src/main/system-permissions.ts#L135-L148) also contains the actual request call. Next diagnostic is the installed DMG's signature/TCC status and native request result, not blindly adding another entitlement. No upstream issue/PR modification is asserted.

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
