# Row content can match while implicit row identity changes

A consumer that records SQLite rowids outside the database can lose the
association during some maintenance operations. The [SQLite VACUUM
documentation](https://sqlite.org/lang_vacuum.html) explicitly warns that
implicit rowids may change when a table has no INTEGER PRIMARY KEY.

We created three fictional tables with the same name values a, b, c,
and rowids 2, 4, 7. One was a plain rowid table, one had an explicit
INTEGER PRIMARY KEY, and one had an index on the name column.
Observed with CPython 3.12.16 / SQLite 3.55.0:

| Operation | Plain rowids | Explicit key | Indexed table rowids |
| --- | --- | --- | --- |
| Online backup API | 2,4,7 | 2,4,7 | 2,4,7 |
| VACUUM INTO | 2,4,7 | 2,4,7 | 2,4,7 |
| In-place VACUUM | 1,2,3 | 2,4,7 | 2,4,7 |

All three operations completed and all three resulting databases passed
integrity_check; the same three name values were present in every table.
The indexed/INTO result is an observation, not a guarantee about future
SQLite releases or other schemas. Prefer an explicit stable application
key, rather than assuming undocumented stability of implicit rowids.

If a particular delivery explicitly requires a previously approved
mapping, retain the source-independent list before maintenance:

```json
[["a",2],["b",4],["c",7]]
```

```sh
python -m examples.sqlite_rowid_review approved.json delivered.db --table records --key name
```

The review matches literal unique nonblank text keys and signed 64-bit
rowids, reporting changed mappings and missing/extra records using row
positions rather than values. Exit 0 is match, 1 is difference, 2 is
unavailable. It does not establish integrity, content equality outside
the chosen key, or overall database correctness. Ordinary rowid tables,
simple identifiers, no shadowing rowid aliases, SQLite 3.37+ table-list
support, 4 MiB reference, 64 MiB database and 100,000 rows only. Operates
on a trusted, **settled independent copy**, never a live database; refuses
existing WAL/SHM/journal sidecars, uses read-only immutable mode, and runs
no maintenance. It cannot prove a copy is settled or fully checkpointed.
No repaired database is produced.

```sh
python -m unittest discover -s tests -p test_sqlite_rowid_review.py -v
```

The test checks native backup and vacuum outputs against separately
queried mappings (not a required implementation-specific vacuum outcome)
and includes a deliberate changed-rowid control, missing and extra rows,
and unavailable table types.
