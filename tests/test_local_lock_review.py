import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from packreceipt.local_lock_review import capture,review
from examples.local_lock_source_replay import replay
from examples.try_local_lock import trial

ROOT=Path(__file__).resolve().parents[1]


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def lock_text(path):
    return 'lock-version="1.0"\ncreated-by="pip"\npackages=[{name="demo",directory={path='+json.dumps(path)+'}}]\n'


@unittest.skipUnless(sys.version_info >= (3,11),"Python 3.11+ stdlib TOML required")
class LocalLockTests(unittest.TestCase):
    def test_install_free_trial(self):
        result=trial()
        self.assertEqual([result[k] for k in ("relocated_exact_exit","changed_source_exit","wrong_contract_pin_exit")],[0,1,2])
        self.assertTrue(result["approved_source_preserved"])

    def test_pinned_exact_tree_and_relative_parent(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp);locks=root/"locks";locks.mkdir();pkg=root/"pkg";pkg.mkdir()
            src=pkg/"payload.py";src.write_bytes(b"approved")
            lock=locks/"pylock.toml";lock.write_text(lock_text("../pkg"),encoding="utf8")
            contract=root/"approved.json"
            result=capture(root,lock,contract,sha(lock))
            before=review(root,lock,contract,result["contract_sha256"])
            self.assertTrue(before["matched"])
            src.write_bytes(b"changed")
            (pkg/"extra.txt").write_text("extra",encoding="utf8")
            after=review(root,lock,contract,result["contract_sha256"])
            self.assertFalse(after["matched"])
            self.assertEqual(after["packages"]["demo"]["changed"],["payload.py"])
            self.assertEqual(after["packages"]["demo"]["added"],["extra.txt"])
            src.unlink()
            self.assertEqual(review(root,lock,contract,result["contract_sha256"])["packages"]["demo"]["removed"],["payload.py"])
            with self.assertRaises(FileExistsError):capture(root,lock,contract,sha(lock))
            cmd=[sys.executable,"-S","-B","-m","packreceipt","pip-local-source-review",str(root),str(lock),
                 str(contract),"--require-contract-sha256",result["contract_sha256"]]
            proc=subprocess.run(cmd,cwd=ROOT,capture_output=True,timeout=15)
            self.assertEqual(proc.returncode,1,proc.stderr)
            self.assertEqual(json.loads(proc.stdout)["packages"]["demo"]["removed"],["payload.py"])
            cmd[-1]="0"*64
            self.assertEqual(subprocess.run(cmd,cwd=ROOT,capture_output=True,timeout=15).returncode,2)
            lock.write_text(lock_text("../pkg")+"\n",encoding="utf8")
            with self.assertRaises(ValueError):review(root,lock,contract,result["contract_sha256"])

    def test_refuse_escape_and_mixed_lock(self):
        with TemporaryDirectory() as tmp:
            parent=Path(tmp);root=parent/"workspace";root.mkdir()
            outside=parent/"outside";outside.mkdir();(outside/"data").write_text("external")
            lock=root/"pylock.toml";out=parent/"contract.json"
            for path in ("../outside","/absolute","C:/bad","bad\\dir"):
                lock.write_text(lock_text(path),encoding="utf8")
                with self.assertRaises(ValueError):capture(root,lock,out,sha(lock))
            pkg=root/"pkg";pkg.mkdir();(pkg/"payload").write_text("a")
            lock.write_text('lock-version="1.0"\ncreated-by="pip"\npackages=[{name="demo",directory={path="pkg"}},{name="wheel",version="1",wheels=[]}]',encoding="utf8")
            with self.assertRaises(ValueError):capture(root,lock,out,sha(lock))
            lock.write_text(lock_text("pkg"),encoding="utf8")
            link=pkg/"alias"
            try:link.symlink_to(outside,target_is_directory=True)
            except (OSError,NotImplementedError):pass
            else:
                with self.assertRaises(ValueError):capture(root,lock,out,sha(lock))

    @unittest.skipUnless(importlib.util.find_spec("pip"),"native pip required")
    def test_actual_unchanged_lock_different_install(self):
        # The native command is experimental and requires pip >=25.1.
        import pip
        if tuple(int(v) for v in pip.__version__.split(".")[:2])<(25,1):
            self.skipTest("pip lock unavailable")
        data=replay()
        self.assertEqual(data,json.loads((ROOT/"examples/local-lock-source-observed.json").read_text()))
