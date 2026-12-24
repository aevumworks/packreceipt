# A database can match its file receipt while missing committed records

PackReceipt compares the files which the sender actually declares. In
SQLite WAL mode, committed changes may reside in a separate journal
before checkpointing. SQLite's [WAL documentation](https://sqlite.org/wal.html#the_wal_file)
explains why separating the main database file from this state can lose
committed data. The [Online Backup API](https://sqlite.org/backup.html)
provides a database-native snapshot.

Run this **synthetic-only** experiment from the source checkout:

```sh
python -m examples.sqlite_wal_replay
```

The script creates all databases inside a temporary directory. It creates
two fictional rows, checkpoints them, commits an update and a third row,
then compares a deliberately incomplete main-file-only copy with an
export made using SQLite's backup API. No user or external databases
are read. The source connection remains open and idle during the
negative control; no concurrent writes occur during copying. This is
not a backup recipe or a concurrency/crash durability test.

Observed on Python 3.12.16 / SQLite 3.55.0:

| Evidence | Main-file-only negative control | SQLite backup control |
| --- | --- | --- |
| Expected committed rows | 3 | 3 |
| Actual logical rows | 2 | 3 |
| Missing IDs | 1 | 0 |
| Older version of an existing row | 1 | 0 |
| SQLite integrity check | ok | ok |
| Exact expected record values | no | yes |

The negative control's received main file also matched its sender's
main-file-only PackReceipt manifest (one unchanged file). The source
main-file SHA-256 had not changed after the second commit; the fixture
WAL contained 4,152 bytes. A valid byte receipt and a structurally valid
database are not evidence that the sender captured the intended state.

For operational handoffs, use the application's supported snapshot or
SQLite backup method for a new destination and verify the intended
logical records in that exported snapshot. Then create the byte receipt
for the complete, closed export folder. A file hash alone cannot establish
which transactions the application intended to include.
