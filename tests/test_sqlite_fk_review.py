from contextlib import closing
import hashlib
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from examples.sqlite_fk_review import review

APPROVED={"tables":{"parent":[],"child":[{"parent":"parent","columns":[["parent_id","id"]],
                                      "on_update":"NO ACTION","on_delete":"CASCADE"}]}}


@unittest.skipUnless(sqlite3.sqlite_version_info>=(3,37,0),"SQLite 3.37+ required")
class SQLiteFKTests(unittest.TestCase):
    def test_actual_integrity_versus_declared_fk_and_orphan(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);contract=root/"approved.json";contract.write_text(json.dumps(APPROVED),encoding="utf8")
            expected={"good":(True,0,True),"orphan":(False,1,True),"dropped":(False,0,False),
                      "changed_action":(False,0,False)}
            for name,(match,violations,declarations) in expected.items():
                p=root/(name+".db")
                with closing(sqlite3.connect(p)) as db:
                    db.execute("PRAGMA foreign_keys=OFF")
                    db.execute("CREATE TABLE parent(id INTEGER PRIMARY KEY)")
                    fk="" if name=="dropped" else " REFERENCES parent(id) ON DELETE "+("RESTRICT" if name=="changed_action" else "CASCADE")
                    db.execute("CREATE TABLE child(id INTEGER PRIMARY KEY,parent_id INTEGER"+fk+")")
                    db.execute("INSERT INTO parent VALUES(17)")
                    db.execute("INSERT INTO child VALUES(1,?)",(71 if name in {"orphan","dropped"} else 17,))
                    db.commit()
                    self.assertEqual(db.execute("SELECT count(*) FROM parent").fetchone(),(1,))
                    self.assertEqual(db.execute("SELECT count(*) FROM child").fetchone(),(1,))
                    self.assertEqual(db.execute("PRAGMA integrity_check").fetchall(),[("ok",)])
                before=p.read_bytes()
                r=review(p,APPROVED)
                self.assertEqual((r["matched"],r["foreign_key_violations"],r["declared_relations_match"]),(match,violations,declarations))
                self.assertTrue(r["integrity_ok"])
                self.assertEqual(r["artifact_sha256"],hashlib.sha256(before).hexdigest())
                cli=subprocess.run([sys.executable,"-S","-B","-m","examples.sqlite_fk_review",str(p),str(contract)],
                                   capture_output=True,timeout=30)
                self.assertEqual(cli.returncode,int(not match),cli.stderr)
                self.assertEqual(json.loads(cli.stdout),{**r,"contract_sha256":hashlib.sha256(contract.read_bytes()).hexdigest()})
                self.assertEqual(before,p.read_bytes())
                self.assertFalse(any(Path(str(p)+s).exists() for s in ("-wal","-shm","-journal")))
            print("SQLite actual four databases: all integrity_check ok and row counts equal; orphan, dropped relationship and changed delete action refused")

    def test_sidecar_and_implicit_columns_are_unavailable(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"db.sqlite"
            with closing(sqlite3.connect(p)) as db:
                db.executescript("CREATE TABLE parent(id INTEGER PRIMARY KEY);CREATE TABLE child(parent_id INTEGER REFERENCES parent);")
            with self.assertRaises(ValueError):review(p,APPROVED)
            Path(str(p)+"-wal").write_bytes(b"fixture")
            with self.assertRaises(ValueError):review(p,APPROVED)

    def test_actual_composite_mapping_with_equal_symmetric_data(self):
        expected={"tables":{"parent":[],"child":[{"parent":"parent","columns":[["a","a"],["b","b"]],
                                                 "on_update":"NO ACTION","on_delete":"NO ACTION"}]}}
        with tempfile.TemporaryDirectory() as tmp:
            for name,target in [("good","a,b"),("reordered","b,a")]:
                p=Path(tmp)/(name+".sqlite")
                with closing(sqlite3.connect(p)) as db:
                    db.executescript("CREATE TABLE parent(a INTEGER,b INTEGER,PRIMARY KEY(a,b));"
                                     "CREATE TABLE child(a INTEGER,b INTEGER,FOREIGN KEY(a,b) REFERENCES parent("+target+"));"
                                     "INSERT INTO parent VALUES(1,1);INSERT INTO child VALUES(1,1);")
                result=review(p,expected)
                self.assertTrue(result["integrity_ok"])
                self.assertEqual(result["foreign_key_violations"],0)
                self.assertEqual(result["matched"],name=="good")
