# Three gates: approved plan, correct output, faithful transfer

A byte receipt can faithfully preserve an incorrect package. A producer
can also run under a valid but outdated plan with weaker acceptance
criteria. The tools answer different questions:

- BatchReceipt's optional pinned contract digest requires the independently
  approved plan snapshot before launch.
- A declared artifact SHA-256 checks the expected output bytes, not just
  the path or JSON syntax.
- PackReceipt checks the complete frozen sender bundle at the receiver,
  including the copied contract, acceptance JSON and artifacts.

The native two-program replay uses an exact clean BatchReceipt source
checkout at `19ff131f33ccfd71a3dee31ef4453a0809c092d1`:

```sh
python -B -m examples.contract_pin_handoff --batch-checkout /path/to/batchreceipt
```

The synthetic approved JSON payload is `{"v":11}`; an equally long valid
payload `{"v":22}` is the wrong output. The old plan has identical input and
path but omits its expected SHA-256. Two independent executions returned
the same aggregate observations:

| Scenario | BatchReceipt exit | PackReceipt transfer exit |
|---|---:|---:|
| Stale plan, no pin, wrong payload deliberately frozen for diagnosis | 0 | 0 |
| Stale plan, independently approved pin | 2 before producer starts | not run |
| Approved pin, wrong payload | 1 (retry input) | not run |
| Approved pin, correct payload | 0 | 0 |
| Correct bundle frozen, receiver payload changed | — | 1 |

In the diagnostic first row the wrong package is reproduced faithfully:
transfer equality is not proof of prior approval. In the successful
scenario the producer stage is left unchanged, then a separate complete
bundle is copied and receipted. The approved digest must be retained
independently; the receipt is not a signature or automatic publication
authorization. The synthetic replay does not assume arbitrary reports
are trustworthy, inspect customer data, or prove simultaneous snapshots.


## Receiver-side recheck without the producer

Use the current development sources of both products for a complete
receiver review. The approved sender receipt digest is kept separately
from the received receipt; the approved contract digest is retained
independently as well.

```sh
# From the PackReceipt checkout, store reports OUTSIDE received/.
python -m packreceipt verify sender-receipt.json received \
  --require-manifest-sha256 APPROVED_RECEIPT_SHA256 \
  --html transfer.html --json transfer.json

# From any working directory with BatchReceipt's script accessible.
python /path/to/batchreceipt/batchreceipt.py --verify-stage \
  --contract received/contract.json --stage received/artifacts \
  --require-contract-sha256 APPROVED_CONTRACT_SHA256
```

Replace the uppercase placeholders with the corresponding independently
approved lowercase SHA-256 digests. Only proceed after both checks
succeed; in the replay both are intentionally run for diagnostic evidence
even when transfer fails.

| Received synthetic bundle | Pinned transfer | Pinned read-only artifact review |
| --- | ---: | ---: |
| Entire stale bundle plus its matching stale receipt | 2 | 2 |
| Approved bundle plus approved receipt | 0 | 0 |
| Approved receipt, receiver payload changed to same-length wrong JSON | 1 | 1 |

Both controls deliberately use the same approved pins. The stale pair
passes ordinary unpinned transfer but cannot satisfy the independent
approval. The receiver review neither creates a new stage nor launches a
producer; all received-file SHA-256 values before and after both checks
remain identical, and the JSON explicitly says `producer_executed: false`.
The receiver checks do not authenticate the approval source or prove the
producer's earlier execution. Reports remain separate from the receiver
bundle. No release of either tool is implied.
