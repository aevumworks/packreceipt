# Delivered documentation paths

A successful archive transfer does not establish that the documentation shipped
with it can navigate to its examples. This optional read-only check accepts a
pinned source ZIP and an explicitly approved roster of Markdown documents. It
uses a real CommonMark token parser, resolves local link/image destinations
within the declared archive root without extraction, and checks exact case-sensitive
file/directory membership. Reference-style links and encoded spaces work;
code examples do not generate link findings. It never fetches or executes
links, or rewrites documents.

Install the optional parser in your own environment:
`python -m pip install markdown-it-py==4.0.0`.

```sh
python -B -m packreceipt.markdown_delivery_review plan.json source.zip \
  --plan-sha256 PLAN_SHA --archive-sha256 ARCHIVE_SHA
```

Plan: `{"root":"repository-commit","documents":["README.md","docs/guide.md"]}`.
The roster is approved separately from the delivered archive. Missing selected
documents and unresolved local destinations fail; all unselected Markdown
paths are reported separately. External or root-absolute URLs, raw HTML link
attributes, and heading fragments are **not validated**. This is a path-only
contract, not a full website or security checker. The archive and documents
are bounded, ordinary local files; exit 0 matches, 1 differs, 2 unavailable
or invalid evidence. No general ZIP extraction or arbitrary URL retrieval.

## Real portfolio replay

On 2027-01-01 Beijing time, 14 exact source ZIPs were independently downloaded
from the Aevum public repositories. An initial all-document pass examined 682
Markdown files and 1,948 local destinations. Seven missing paths all belonged
to CueTax's historical, partial HandoffCut README fixture. Its original text
was deliberately preserved; it is not a docs entry point. The explicitly
scoped replay below names 681 documents and reports the excluded
`fixture/README.md` separately. All 1,937 local path destinations in scope
resolve. This is independently repeated local path acceptance, not an
adoption or live availability measurement.

[Exact approved corpus roster](markdown-delivery-corpus.json) contains the
14 repository/commit/archive pins and selected document paths.
[Observed result](markdown-delivery-corpus-observed.json) contains per-archive
counts and hashes of the individual receipts.
Download those exact GitHub source ZIPs, name them by the repository keys
(e.g. `CueTax.zip`, `PackReceipt.zip`) and place them in a trusted directory:

```sh
python -B -m examples.markdown_delivery_corpus ./downloads
python -B -m examples.markdown_delivery_corpus ./downloads CueTax PackReceipt
```

The two named archives are also replayed in CI without accessing their links.
The corpus plan documents exactly what was audited, rather than silently
ignoring the historical fixture during verification.
