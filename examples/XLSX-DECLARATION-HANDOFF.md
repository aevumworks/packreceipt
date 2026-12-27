# Workbook declaration acceptance before and after ZIP delivery

A report can have the expected rows, values and archive checksums while
its stored filter criteria or print area changed before delivery. The
opposite is also possible: a semantically acceptable workbook can have
different package bytes. Do not use either fact as a reason to silently
accept a changed delivery.

This native replay uses fictional records and guides only. It runs the
[BatchReceipt declaration receipt](https://github.com/aevumworks/batchreceipt/blob/56e0d523eccce7eb53497d1e61c59ba323a76ae3/examples/XLSX-DECLARATION-RECEIPT.md#filter-and-print-declarations-on-the-very-same-snapshots)
against the approved workbook at the sender and recipient, and PackReceipt
against an independently frozen sender file manifest. The selected checks
are ordinary worksheet AutoFilter and exact stored print-area declarations;
the former opts into three schema boolean defaults.

## Run the actual replay

In two adjacent checkouts, use this PackReceipt source and the
[pinned BatchReceipt source](https://github.com/aevumworks/batchreceipt/archive/56e0d523eccce7eb53497d1e61c59ba323a76ae3.zip).
From the PackReceipt root:

```sh
python -m pip install openpyxl==3.1.5 pandas==2.2.3 numpy==2.3.5
python -B -m examples.xlsx_declaration_handoff --batchreceipt-root ../batchreceipt
```

No live model, account, external file or Excel installation is needed.
All seven temporary ZIPs pass CRC, and pandas reads the same three rows
and Count total 6 from every delivered workbook. The actual observed
[JSON report](observed-xlsx-declaration-handoff.json) separates all gates:

| Case | Sender declarations | Exact ZIP manifest | Recipient declarations | Accepted by all gates |
| --- | ---: | --- | ---: | --- |
| Accepted | 0 | match | 0 | yes |
| Filter + print changed before freeze | 1 | match | 1 | no |
| Filter + print changed after freeze | 0 | different | 1 | no |
| Unsupported custom filter before freeze | 2 | match | 2 | no |
| Workbook repacked after freeze | 0 | different | 0 | no |
| Repacked workbook reviewed before freeze | 0 | match | 0 | yes |
| Guide missing in transport | 0 | different | 0 | no |

The package-only rewrite changes the workbook's internal ZIP compression
but preserves every inner entry's name and bytes. It still fails the
original exact delivery receipt. In the separately accepted control,
the sender explicitly reviews the new workbook before freezing its bytes.
An unavailable declaration is never treated as a pass. The rejected
sender snapshots are deliberate negative controls, not a recommended
production workflow.

Use the same sequence on a trusted, quiet real deliverable: first approve
the required data and declarations, then freeze the approved bytes
and required companion files, then compare the receiving ZIP to that
manifest and rerun the required acceptance checks. Keep the manifest
outside the delivery folder and under independent control. See the
[read-only ZIP review](ZIP-MANIFEST-REVIEW.md) for exact command syntax.
Do not re-freeze after a mismatch unless the replacement is separately
reviewed and approved. This example does not assert filter behavior,
printed appearance, full Excel validity, authenticity or safe extraction.
