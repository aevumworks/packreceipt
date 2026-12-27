# Actual image recovery, not just a fictional file-writing producer

If ImageMagick processes a batch but its surrounding script fails to
propagate a per-input error, a successful wrapper exit does not tell
you which complete output groups were delivered. Recovery should use
a fresh stage and preserve the selected source bytes before assembly.

Download the pinned [BatchReceipt source](https://github.com/aevumworks/batchreceipt/archive/b6b696203c744ae102febe0db727873be90f52ce.zip)
and extract it separately. From this PackReceipt source root, run:

```sh
python -S -B -m examples.imagemagick_recovery_replay --batchreceipt-root /path/to/batchreceipt-b6b696203c744ae102febe0db727873be90f52ce --imagemagick /usr/bin/magick
```

Use the actual path to your trusted ImageMagick executable; an ImageMagick
`convert` executable is also accepted, not the Windows volume tool.
The example checks its reported version before using it. It needs Python
3.10+ and ImageMagick, no model or paid API. This is an offline fixture
with only temporary invented inputs and outputs.

- Create a valid red 32×32 PPM and an intentionally invalid second PPM.
  Run actual ImageMagick `-negate -strip -depth 8` conversions and record
  their native status in per-input JSON. The wrapper **deliberately**
  ignores native failures to model a common integration error.
- The independent original contract expects exact PPM bytes representing
  cyan and yellow (per-channel inversion of pure red and blue) and
  matching JSON input IDs. Native ImageMagick succeeds for the first,
  fails for the second, while the wrapper exits zero. Receipt exits 1.
- Select only the failed input's whole group, then explicitly supply a
  corrected fictional blue PPM in a separate source directory. Its actual
  conversion succeeds and logical recovery passes. Original bad input
  and original output stage remain unchanged. Retain the exact selected
  source roster and project it into a PackReceipt manifest before assembly.

| Assembled candidate | Original semantic contract exit | Selected-source bytes match |
| --- | ---: | --- |
| Correct recovered group | 0 | yes |
| Old b.json, same ID, valid recovered image | 0 | **no** |
| Wrong same-size b.ppm, valid recovered JSON | 1 | **no** |

The [actual observed report](imagemagick-recovery-observed.json) was
produced with ImageMagick 7.1.1-43. The old JSON's native failure status
and note differ despite the same ID; the scoped semantic contract does
not check these fields. The selected byte manifest catches both incorrect
assemblies. The PPM expected bytes were constructed independently from
constant colors, rather than computed by first trusting the producer.

This is not a bug report against ImageMagick, an arbitrary image-quality
metric, a recommendation to rerun an unapproved operation, or an atomic
filesystem snapshot. Real pipelines should propagate per-input tool
errors and use their independently approved contracts. All operations
in this example are confined to original fictional temporary files.
