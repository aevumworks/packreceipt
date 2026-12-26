from contextlib import closing
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from examples.sqlite_rowid_review import review,read_db


class SQLiteRowidTests(unittest.TestCase):
    def test_native_backup_vacuum_and_independent_id_contract(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp);source=root/"source.db";backup=root/"backup.db";into=root/"into.db"
            pairs=[["a",2],["b",4],["c",7]]
            ref=root/"approved.json";ref.write_text(json.dumps(pairs),encoding="utf-8")
            with closing(sqlite3.connect(source)) as c:
                c.executescript("CREATE TABLE implicit(name TEXT); CREATE TABLE explicit(id INTEGER PRIMARY KEY,name TEXT); CREATE TABLE indexed(name TEXT); CREATE INDEX idx ON indexed(name);")
                for table in ("implicit","explicit","indexed"):
                    c.executemany(f"INSERT INTO {table}(name,rowid) VALUES(?,?)",pairs)
                c.commit()
                with closing(sqlite3.connect(backup)) as b:
                    c.backup(b)
                c.execute("VACUUM INTO ?",(str(into),))
                c.execute("VACUUM")
            for db in (source,backup,into):
                old=db.read_bytes()
                for table in ("implicit","explicit","indexed"):
                    with closing(sqlite3.connect(db)) as c:
                        self.assertEqual(c.execute("PRAGMA integrity_check").fetchone()[0],"ok")
                        self.assertEqual(c.execute(f"SELECT name FROM {table} ORDER BY name").fetchall(),[("a",),("b",),("c",)])
                        actual=c.execute(f"SELECT name,rowid FROM {table} ORDER BY name").fetchall()
                    expected=[i+1 for i,(name,rowid) in enumerate(actual) if rowid!=pairs[i][1]]
                    report=review(ref,db,table,"name")
                    self.assertEqual([x["reference_row"] for x in report["issues"]],expected)
                    if table=="explicit" or db==backup:
                        self.assertTrue(report["matched"])
                self.assertEqual(db.read_bytes(),old)
            # Deterministic control independent of SQLite's vacuum policy.
            with closing(sqlite3.connect(backup)) as c:
                c.execute("UPDATE implicit SET rowid=10 WHERE name='b'");c.commit()
                c.execute("DELETE FROM indexed WHERE name='b'")
                c.execute("INSERT INTO indexed(rowid,name) VALUES (10,'extra')");c.commit()
                c.execute("CREATE TABLE shadow(rowid INTEGER,name TEXT)")
                c.execute("CREATE VIEW v AS SELECT * FROM implicit");c.commit()
            self.assertEqual([x["status"] for x in review(ref,backup,"implicit","name")["issues"]],["rowid_changed"])
            self.assertEqual([x["status"] for x in review(ref,backup,"indexed","name")["issues"]],["missing","extra"])
            for table in ("shadow","v","nonexistent"):
                with self.assertRaises(ValueError):
                    read_db(backup,table,"name")
            for db,table,code in ((backup,"explicit",0),(backup,"implicit",1),(backup,"shadow",2)):
                proc=subprocess.run([sys.executable,"-m","examples.sqlite_rowid_review",str(ref),str(db),"--table",table,"--key","name"],capture_output=True,text=True)
                self.assertEqual(proc.returncode,code,proc.stderr)
            self.assertFalse(Path(str(backup)+"-wal").exists())
            Path(str(backup)+"-wal").touch()
            with self.assertRaises(ValueError):
                read_db(backup,"implicit","name")
