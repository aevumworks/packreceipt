# The bytes assembled from recovered inputs need their own approval

[BatchReceipt's logical recovery verifier](https://github.com/aevumworks/batchreceipt/blob/b6b696203c744ae102febe0db727873be90f52ce/README.md#verify-a-recovered-delivery-without-merging-stages-development-source)
can recheck original and recovered input groups without copying them.
When a person later assembles those files for transfer, a stale
otherwise-valid artifact from the first run can still be chosen.
A manifest made after that mistake faithfully certifies the wrong
assembly's bytes. This is the real workflow gap exercised here.

Use the pinned companion source ZIP from
[BatchReceipt b6b6962](https://github.com/aevumworks/batchreceipt/archive/b6b696203c744ae102febe0db727873be90f52ce.zip);
the replay checks the core script SHA-256 independently before execution.

```sh
python -S -B -m examples.recovery_handoff_replay --batchreceipt-root /path/to/batchreceipt-b6b696203c744ae102febe0db727873be90f52ce
```

A fictional first producer delivers good input 001 and input 002 with
a valid JSON identity but a wrong binary digest. The selector retains
both input 002 artifacts. A **separate** fictional producer delivers
input 002 in a new directory, and read-only logical recovery passes.

The independent selected-byte manifest is now projected directly from
BatchReceipt's successful `--verify-recovery --include-byte-roster` receipt,
with **whole input** source selection. The adapter checks the original
contract and previous receipt pins, exact planned paths and chosen
source stages, and validates the PackReceipt manifest. As an independent
control, its entries must match separate actual scans of the two source
stages. No approval is generated from the final assembly.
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

### Project a retained recovery receipt to a manifest

For trusted receipts already reviewed using the BatchReceipt flag,
use the exact contract, initial receipt digest, recovery receipt and
selected IDs that were approved independently. From the PackReceipt source:

```sh
python -S -B -m examples.project_recovery_roster --contract plan.json --require-contract-sha256 <contract-pin> --require-initial-receipt-sha256 <first-receipt-pin> --recovery-receipt recovered-receipt.json --require-recovery-sha256 <recovery-receipt-pin> --selected-id 002 > selected-manifest.json
```

Repeat `--selected-id` for each approved input group. Replace the pin
placeholders with the previously recorded lowercase SHA-256 digests;
do not derive approval from received files. The command reads the
contract and recovery receipt within 8 MiB each, rejects duplicate JSON
members and mismatched pins, validates membership and emits JSON on
stdout only. Use a new manifest path outside both source and delivery
stages. A rejected invocation exits 2 without a manifest on stdout.
Shell redirection itself can still create an empty file on failure.
The independently retained initial receipt hash and selected IDs are
trust inputs, not inferred authorization.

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
byte-for-byte unchanged. The adapter accepts trusted verified receipts and reviewed plan/selection,
not arbitrary untrusted evidence. The example is not a general assembly command,
an atomic snapshot, receipt authenticity, a retry authorization, or a
proof of external effects. It never copies or transfers user files.


### Real producer: recover an ImageMagick batch

[Run the native image recovery example](IMAGEMAGICK-RECOVERY.md) with
the same pinned BatchReceipt source. A deliberately incomplete wrapper
returns zero even after one actual image conversion fails; a separate run
with a corrected fictional input recovers only its whole group. Correct
pixel output and stale same-identity metadata are independently checked.

### Localized media delivery

[Three gates for a native subtitle batch](SUBTITLE-DELIVERY-HANDOFF.md)
combine BatchReceipt inventory, CadenceWitness script roles, and
PackReceipt's independently frozen delivery bytes. Exact semantic
equality and exact approved byte equality remain distinct.
