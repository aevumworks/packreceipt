# PDF attachment acceptance before and after a transfer

A transport receipt cannot show that a PDF was correct before the
sender made its manifest. In this native replay, a fictional two-page
PDF includes a catalog attachment. Moving the same attachment bytes
and filename to page 2 leaves all annotation-free page pixels equal.
Independent pypdf and PyMuPDF confirm the original and relocated
payloads. A separate guide must also arrive.

Use SheetRelink's explicit catalog/page review before packaging,
PackReceipt's ZIP membership and digest check against the approved
sender manifest, and the semantic review again after delivery.

| Actual local case | Producer PDF scope | ZIP transport | Received PDF scope |
| --- | --- | --- | --- |
| Approved | matches | matches | matches |
| Same content, repacked | matches | matches | matches |
| Relocated before manifest freeze | differs | matches | differs |
| Relocated after manifest freeze | matches | differs | differs |
| Guide omitted after freeze | matches | differs | matches |
| Guide replaced after freeze | matches | differs | matches |

All six native ZIP CRC checks pass. The relocated attachment retains
its payload bytes, but its location is different. A matching receipt
of an already-rejected document is not approval; freeze the manifest
only after semantic acceptance. The third line deliberately freezes
the rejected fixture to illustrate that distinction, not a practice
to follow. Both missing and modified guide controls are detected
independently of PDF semantics.

From a source checkout of PackReceipt, make PyMuPDF 1.26.6 and pypdf
6.21.4 available and obtain the [pinned SheetRelink source](https://github.com/aevumworks/sheetrelink/tree/360aff7652bab40013542bcb9e67d7d5142f7411).
Run this closed, local synthetic replay:

```sh
python -B -m examples.pdf_attachment_handoff --sheetrelink-root /path/to/pinned-sheetrelink
```

Two actual local runs yielded identical [observed JSON](observed-pdf-attachment-handoff.json).
The receipt checks only explicit PDF attachment scopes and approved
ZIP paths/bytes, not PDF authenticity, engineering approval, pixels
including annotations, arbitrary archive extraction, or attachment
safety. It does not execute attachments or send data externally.
