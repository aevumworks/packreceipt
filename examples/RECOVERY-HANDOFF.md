# The bytes assembled from recovered inputs need their own approval

[BatchReceipt's logical recovery verifier](https://github.com/aevumworks/batchreceipt/blob/d8616b81fa20af2b8d9e1655c7a9d694f08b2bb0/README.md#verify-a-recovered-delivery-without-merging-stages-development-source)
can recheck original and recovered input groups without copying them.
When a person later assembles those files for transfer, a stale
otherwise-valid artifact from the first run can still be chosen.
A manifest made after that mistake faithfully certifies the wrong
assembly's bytes. This is the real workflow gap exercised here.

Use the pinned companion source ZIP from
[BatchReceipt d8616b8](https://github.com/aevumworks/batchreceipt/archive/d8616b81fa20af2b8d9e1655c7a9d694f08b2bb0.zip);
the replay checks the core script SHA-256 independently before execution.

```sh
python -S -B -m examples.recovery_handoff_replay --batchreceipt-root /path/to/batchreceipt-d8616b81fa20af2b8d9e1655c7a9d694f08b2bb0
```

A fictional first producer delivers good input 001 and input 002 with
a valid JSON identity but a wrong binary digest. The selector retains
both input 002 artifacts. A **separate** fictional producer delivers
input 002 in a new directory, and read-only logical recovery passes.

The independent selected-byte manifest is composed from scans of the
two reviewed source stages, with **whole input** source selection.
No final assembled directory is used as the source of this approval.
The old and recovered JSONs carry the same checked identity but
different unpinned note text, so the declared semantic checks alone do
not distinguish them. Four actual assembly and ZIP delivery controls:

| Case | Sender semantic | Assembly matches selected bytes | ZIP CRC | Naively frozen assembly matches receiver | Selected bytes match receiver | Receiver semantic |
| --- | --- | --- | --- | --- | --- | --- |
| Correct | pass | yes | pass | yes | yes | pass |
| Stale JSON copied before freeze | pass | **no** | pass | yes | **no** | pass |
| Stale JSON substituted after freeze | pass | yes | pass | no | **no** | pass |
| Binary omitted after freeze | pass | yes | pass | no | **no** | fail |

The declared three-file count agrees in the first three cases. A
passing ZIP CRC validates encoded archive content, not whether the
original selected content was delivered. The second case demonstrates
why the intended selected-source manifest must be made before copying,
not reconstructed from a possibly wrong assembly.

For a real trusted quiet delivery: verify the two original/recovered
stages, independently retain the selected source-byte roster (selected
input groups entirely from recovery, other groups from original),
compare the proposed assembly to that roster, verify its full original
semantic contract, then freeze the accepted assembly and check the
recipient against the approved receipt. Do not mix partial groups or
regenerate approval from received files. If a source changes, re-review
it before freezing.

The [recorded report](recovery-handoff-observed.json) uses actual two-tool
CLIs and ZIPs, all invented temporary inputs; both source stages are
byte-for-byte unchanged. The example is not a general assembly command,
an atomic snapshot, receipt authenticity, a retry authorization, or a
proof of external effects. It never copies or transfers user files.
