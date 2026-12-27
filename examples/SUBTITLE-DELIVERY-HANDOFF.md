# Three independent gates for localized subtitle delivery

A batch can contain every requested file and still deliver a subtitle
package with the wrong script declaration. Conversely, the right
semantic content can arrive in different container bytes. Keep these
questions separate: did every intended file arrive, do explicitly
approved subtitles and roles match, and did the exact approved bytes
survive transfer?

Download the two pinned companion sources separately:
[BatchReceipt](https://github.com/aevumworks/batchreceipt/archive/b6b696203c744ae102febe0db727873be90f52ce.zip)
and [CadenceWitness](https://github.com/aevumworks/cadencewitness/archive/f03dd62f4386b56113173db81375880883837981.zip).
With Python, FFmpeg/ffprobe and MKVToolNix on PATH, run:

```sh
python -S -B -m examples.subtitle_delivery_handoff --batchreceipt-root /path/to/batchreceipt-b6b696203c744ae102febe0db727873be90f52ce --cadencewitness-root /path/to/cadencewitness-f03dd62f4386b56113173db81375880883837981
```

The replay checks selected companion source hashes, creates two fictional
episodes with distinct original simplified/traditional cues, and uses
actual MKVToolNix and FFmpeg to construct the variants. There is no audio,
video or customer content. The original contract expects two nonempty
MKV files, and independent subtitle contracts explicitly declare their
script, exact packet identities and role flags. Only after sender
inventory and semantic acceptance is the correct source frozen. The
counterfactual naïve manifest freezes any proposed assembly regardless
of its semantic status. All copies and edits are in temporary folders.

| Case | Sender inventory | Sender script | Naïve frozen bytes match | Approved bytes match | Receiver inventory | Receiver script |
| --- | ---: | ---: | --- | --- | ---: | ---: |
| Correct | 0 | 0 | yes | yes | 0 | 0 |
| Swapped scripts before freeze | 0 | 1 | yes | no | 0 | 1 |
| FFmpeg copy loses declarations before freeze | 0 | 2 | yes | no | 0 | 2 |
| Swapped scripts after freeze | 0 | 0 | no | no | 0 | 1 |
| Reordered tracks after freeze | 0 | 0 | no | no | 0 | 0 |
| Episode omitted after freeze | 0 | 0 | no | no | 1 | 2 |

All cases except the last have both expected nonempty files. The reordered
case is semantically acceptable under the scoped subtitle contract but
must be reviewed as a new byte delivery before approval; do not replace
the existing manifest solely because the received bytes differ.
The native batch script receipt preserves per-episode IDs, including
unverified ones. Only the correct delivery passes every gate.

[Recorded native report](subtitle-delivery-observed.json) includes
all per-input result lists. This is scoped to trusted, quiet local
stages and independently approved exact cue/script contracts; it does
not establish translation quality, visual playback, authenticity,
physical-file independence or an atomic snapshot. No customer files
are written or transmitted.
