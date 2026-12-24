"""Synthetic SQLite delivery study: byte receipt is not logical snapshot completeness."""
import json
from contextlib import closing
from hashlib import sha256
from pathlib import Path
import shutil
import sqlite3
import tempfile

from packreceipt.core import compare, scan


def read_records(path):
    # Only paths created by this fixture are opened. This is intentionally
    # not a generic live-database copy, recovery or migration command.
    with closing(sqlite3.connect(path)) as connection:
        integrity = connection.execute("PRAGMA integrity_check").fetchone()[0]
        rows = connection.execute("SELECT id, version FROM records ORDER BY id").fetchall()
    return integrity, rows


def replay():
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        main = root / "source.db"
        sender, receiver, exported = (root / n for n in ("sender", "receiver", "backup"))
        for folder in (sender, receiver, exported):
            folder.mkdir()
        with closing(sqlite3.connect(main)) as source:
            if source.execute("PRAGMA journal_mode=WAL").fetchone()[0] != "wal":
                raise RuntimeError("WAL mode unavailable for the temporary fixture")
            source.execute("PRAGMA wal_autocheckpoint=0")
            source.execute("CREATE TABLE records(id INTEGER PRIMARY KEY, version INTEGER NOT NULL)")
            source.executemany("INSERT INTO records VALUES (?,?)", [(1,1),(2,1)])
            source.commit()
            if source.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()[0] != 0:
                raise RuntimeError("fixture initial checkpoint incomplete")
            before = sha256(main.read_bytes()).hexdigest()
            source.execute("UPDATE records SET version=2 WHERE id=1")
            source.execute("INSERT INTO records VALUES (3,1)")
            source.commit()
            expected = source.execute("SELECT id,version FROM records ORDER BY id").fetchall()
            after = sha256(main.read_bytes()).hexdigest()
            wal_size = main.with_name("source.db-wal").stat().st_size

            # Deliberately incomplete negative control: copy only the main
            # file while the idle fixture connection still holds its WAL.
            # Do not use this as a backup recipe.
            shutil.copyfile(main, sender / "delivery.db")
            shutil.copyfile(sender / "delivery.db", receiver / "delivery.db")
            negative_receipt = compare(scan(sender), scan(receiver))["counts"]

            # Valid control: SQLite's own online backup API, to a new file.
            with closing(sqlite3.connect(exported / "delivery.db")) as target:
                source.backup(target)
            integrity_bad, bad = read_records(receiver / "delivery.db")
            integrity_good, good = read_records(exported / "delivery.db")

        expected_by_id, bad_by_id = dict(expected), dict(bad)
        return {
            "sqlite_version": sqlite3.sqlite_version,
            "synthetic_only": True,
            "source_main_hash_unchanged_after_commit": before == after,
            "wal_bytes_after_commit": wal_size,
            "expected_rows": len(expected),
            "main_only_byte_receipt_counts": negative_receipt,
            "main_only_integrity": integrity_bad,
            "main_only_rows": len(bad),
            "main_only_matches_expected_records": bad == expected,
            "main_only_missing_ids_count": len(expected_by_id.keys() - bad_by_id.keys()),
            "main_only_stale_versions_count": sum(expected_by_id[k] != bad_by_id[k]
                                                  for k in expected_by_id.keys() & bad_by_id.keys()),
            "backup_integrity": integrity_good,
            "backup_rows": len(good),
            "backup_matches_expected_records": good == expected,
        }


if __name__ == "__main__":
    print(json.dumps(replay(), indent=2))
