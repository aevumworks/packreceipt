# Successful media export and a matching transfer can both be misleading

A bundle can be transferred byte-perfectly from its own sender receipt
and still contain output that failed the intended content checks before
it was packaged. This offline recipe combines two actual native media
checks and an independently pinned PackReceipt manifest.

The fixture contains a silent synthetic WAV with two editing cues,
an authored ASS subtitle, and one 384×192 native subtitle sample frame
as RGB24 bytes. FFmpeg 7.1.6 successfully renders with or without the
CJK font and successfully stream-copies the WAV while losing its two cues
but retaining its PCM. All candidate bundles contain the same three
relative paths. Each is actually copied to a fresh receiver directory.

| Candidate | Reference frame | WAV cue/PCM | Receipt of candidate's own bytes | Independently approved bytes |
| --- | ---: | ---: | ---: | ---: |
| Exact | 0 | 0 | 0 | 0 |
| Missing CJK fallback | 1 | 0 | 0 | 1 |
| Missing audio cues | 0 | 1 | 0 | 1 |
| Both | 1 | 1 | 0 | 1 |

Two local replays produced identical [observed JSON](observed-media-handoff.json).
The missing font changes 3,330 pixels; the native render reports four
unresolved glyph lines. The WAV copy has identical PCM but loses cue IDs
1 and 2. The candidate's own frozen receipt faithfully transfers even
the wrong output. The independent reference-byte receipt rejects it.
The frame and cue checks diagnose the relevant differences.

## Repeat with trusted local source checkouts

Use development source, not the older PackReceipt portable release.
The exact companion sources for this experiment were
[CadenceWitness acc9358](https://github.com/aevumworks/cadencewitness/tree/acc93588dbb9d44e5cc4e904efdc14c9df748b79)
and [OnsetWitness dac25ac](https://github.com/aevumworks/onsetwitness/tree/dac25accfe9e8dd7ec0029bf79bdd377c69f92af).
PackReceipt's verifier was
[536cca0](https://github.com/aevumworks/packreceipt/tree/536cca0f89490f13018a110ccd1989cfa2041530);
use the newer source containing this replay script.

```sh
git clone https://github.com/aevumworks/packreceipt.git
git clone https://github.com/aevumworks/cadencewitness.git
git clone https://github.com/aevumworks/onsetwitness.git
git -C cadencewitness checkout acc93588dbb9d44e5cc4e904efdc14c9df748b79
git -C onsetwitness checkout dac25accfe9e8dd7ec0029bf79bdd377c69f92af
cd packreceipt
python -B examples/media_handoff_replay.py --cadence-dir ../cadencewitness --onset-dir ../onsetwitness --latin /usr/share/fonts/truetype/dejavu/DejaVuSans.ttf --cjk /usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc
```

The replay runs code from the two trusted companion checkouts and requires
Linux FFmpeg/libass/Fontconfig and explicit local font files; substitute
suitable installed fonts. It generates only fictional temporary media,
with no music, private files, paid API or GPU. It checks a specific sample
frame and explicit WAV cue metadata, not visual quality, a full film,
language-appropriate glyphs, or audio quality. No fonts are published
with the project.

For actual projects, first approve the intended sample renders and audio
marker mapping, then freeze the accepted stage's bytes and give the
receiver the independent pin. See the companion repos for their separate
native commands and limits.
