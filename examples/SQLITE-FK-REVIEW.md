# SQLite file integrity, foreign-key declarations and actual references are different checks

The official [SQLite PRAGMA documentation](https://sqlite.org/pragma.html#pragma_integrity_check) distinguishes physical/logical integrity from [foreign-key checks](https://sqlite.org/pragma.html#pragma_foreign_key_check). An independent approved relation inventory is also necessary: a database with a removed constraint can have no reported violations.

Native Python SQLite 3.55.0 creates four fictional rollback-journal databases with one parent and one child row each (identical row counts). Every `PRAGMA integrity_check` returns `ok`.

| Case | Integrity | FK violation count | Approved declaration | Receipt |
| --- | --- | ---: | --- | --- |
| Valid reference | ok | 0 | same | match |
| Orphan created with FK enforcement off | ok | 1 | same | reject |
| Same orphan, missing FK declaration | ok | 0 | different | reject |
| Valid reference, CASCADE changed to RESTRICT | ok | 0 | different | reject |

Two more invented databases have symmetric composite-key data, both with zero violations and integrity OK; changing the child-to-parent ordered column pairing changes only the approved declaration comparison. All controls preserve input bytes during review. This is not an SQLite defect; each check answers a different question.

## Reuse the read-only receipt

Create an independently approved JSON object listing every expected ordinary user table, including tables with no foreign keys. For example:

```json
{"tables":{"parent":[],"child":[{"parent":"parent","columns":[["parent_id","id"]],"on_update":"NO ACTION","on_delete":"CASCADE"}]}}
```

The ordered `columns` pairs are child and referenced parent column names. For a composite key use multiple pairs in declaration order. The command compares SQLite's reported FK groups, parent names, exact column pairs, delete/update actions, and exact approved ordinary table inventory; it separately reports actual violations and the integrity result. It does not output row values or rowids.

```sh
python -S -B -m packreceipt sqlite-fk-review received.db approved.json
# Installed command:
packreceipt sqlite-fk-review received.db approved.json --require-contract-sha256 "$APPROVED_SHA256"
python -m unittest discover -s tests -p test_sqlite_fk_review.py -v
```

The optional contract pin compares exact independently approved bytes before opening the database. Successful evidence includes the contract and database SHA-256; the database hash is bracketed by ordinary file metadata checks under the settled-file assumption, not a live or hostile-filesystem snapshot guarantee.

Exit 0 matches all three scoped checks, 1 is a mismatch, 2 is unavailable. The scope requires SQLite 3.37+ and a *settled, small trusted local rollback-journal database* (32 MiB maximum, no WAL/SHM/journal sidecars, no concurrent writers or virtual tables/views, explicit ASCII table and column names). A read-only immutable connection prevents writes, but is inappropriate for a live database or a WAL delivery. The tool refuses WAL-mode header declarations, implicit parent key columns and excessive query/violation budgets. It does not check complete DDL, deferrability, trigger behavior, all constraints or application connection settings, logical row identity, schema migration equivalence or provenance. SQLite's PRAGMA display does not expose every declaration attribute. Do not derive the approved relation inventory from the candidate being reviewed.
