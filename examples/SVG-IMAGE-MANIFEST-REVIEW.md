# Check an unchanged SVG's direct image delivery

The [native PathFidelity experiment](https://github.com/aevumworks/pathfidelity/blob/ec480be42b31faa7f38cdd9c8957e21b2c67db91/linked-image-observed.json)
shows that three identical SVGs produced successful Inkscape exports, but
a missing PNG and a same-length substituted PNG each changed 1,024 pixels.
The fourth (embedded PNG) control was byte-identical at the raster level.

For a delivery where the approved SVG itself must remain unchanged, a
whole-folder comparison is useful but does not tell which assets the
particular SVG directly depends on. This narrower review reads the trusted
SVG and two PackReceipt manifests, never opening or fetching an image URI.

From the source checkout, keep receipts outside the scanned directories:

```sh
python -m packreceipt scan approved --out approved.json
# Preserve this SHA-256 in an independently trusted approval record:
python -c "import hashlib; print(hashlib.sha256(open('approved.json','rb').read()).hexdigest())"
python -m packreceipt scan received --out received.json
python -m examples.svg_image_manifest_review approved/slides/frame.svg slides/frame.svg approved.json received.json --approved-manifest-sha256 <approved-digest>
```

Supply the actual relative document path and the independently recorded
digest (do not regenerate approval from the receiver). The expected
SVG bytes are authenticated against the pinned approval manifest.
A direct reference `assets/tile%20one.png` is checked as
`slides/assets/tile one.png`. The output identifies each path as matched,
missing, or changed by exact size and SHA-256. Exit 0 means all selected
receipt entries match, 1 means a mismatch, and 2 means the review is
unavailable or unsupported. Other unrelated files are not compared.

## Deliberately limited scope

- One UTF-8 SVG (up to 1 MiB), direct SVG namespace `image` elements and
  one plain or xlink href each; at least one external local image.
- Simple relative URI paths below the SVG directory; percent-encoded
  spaces/non-ASCII UTF-8 supported. Parent traversal, encoded separators,
  absolute/scheme URLs, query/fragment, conflicting hrefs, DTD/entity
  declarations and xml:base are refused, not resolved.
- Common embedded raster data URI declarations are counted, not decoded;
  unchanged document digest covers their bytes, not render quality.
- No CSS or external fonts, script behavior, filter image references, use
  expansion, recursive SVG dependencies, network, portability semantics,
  or correctness of image contents is assessed. This is not a sanitizer.
- Receipt comparison is against recorded metadata; use a fresh receiver
  scan in a quiet, trusted directory. It cannot authenticate an
  independently supplied, fabricated receiver manifest. Use the full
  PackReceipt verification for exact overall folder delivery.

The tests exercise actual scanned folders, same-length substitution,
missing image, altered SVG, incorrect pin, incomplete approved receipts
and unsupported URI/XML cases. They do not run any untrusted SVG.
