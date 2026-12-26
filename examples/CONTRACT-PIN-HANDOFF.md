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
checkout at `12b7925dfa572c8751cc1f6447f0834ac3da1bc5`:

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
