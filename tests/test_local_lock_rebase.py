import tempfile,unittest,sys,subprocess
from unittest.mock import patch
from pathlib import Path
from packreceipt.local_lock_rebase import rebase
from packreceipt.local_lock_review import sha,roster
class LocalRebaseTests(unittest.TestCase):
    @unittest.skipUnless(sys.version_info >= (3,11),"Python 3.11+ stdlib TOML required")
    def test_candidate_locations_and_exclusivity(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t).resolve();(root/"pkg").mkdir();(root/"app"/"locks").mkdir(parents=True)
            original=root/"pylock.toml";raw=b'lock-version="1.0"\ncreated-by="test"\n[[packages]]\nname="demo"\n[packages.directory]\npath="pkg"\neditable=true\n'
            original.write_bytes(raw)
            dest=root/"app"/"locks"/"pylock.toml"
            result=rebase(root,original,dest,sha(raw))
            self.assertTrue(result["matched_locations"]);self.assertIn(b'path = "../../pkg"',dest.read_bytes())
            self.assertEqual(roster(root,original,raw),roster(root,dest,dest.read_bytes()))
            self.assertEqual(original.read_bytes(),raw)
            with self.assertRaises(ValueError):rebase(root,original,dest,sha(raw))
            with self.assertRaises(ValueError):rebase(root,original,root/"pkg"/"pylock.toml",sha(raw))
            with self.assertRaises(ValueError):rebase(root,original,dest,"0"*64)

    def test_missing_toml_parser_is_refused(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t).resolve()
            with patch.dict(sys.modules,{"tomllib":None}):
                with self.assertRaisesRegex(ValueError,"Python 3.11"):
                    rebase(root,root/"pylock.toml",root/"candidate"/"pylock.toml","0"*64)
            self.assertEqual(list(root.iterdir()),[])
        if sys.version_info < (3,11):
            result=subprocess.run([sys.executable,"-S","-B","-m","packreceipt.local_lock_rebase",
                "missing-root","missing-lock","missing-target","--require-lock-sha256","0"*64],
                capture_output=True)
            self.assertEqual(result.returncode,2)
            self.assertNotIn(b"Traceback",result.stderr)

    @unittest.skipUnless(sys.version_info >= (3,11),"Python 3.11+ stdlib TOML required")
    def test_primary_command(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t).resolve(); (root/"pkg").mkdir(); (root/"新目录 space").mkdir()
            original=root/"pylock.toml"
            raw=b'lock-version="1.0"\ncreated-by="test"\npackages=[{name="demo",directory={path="pkg"}}]\n'
            original.write_bytes(raw)
            dest=root/"新目录 space"/"pylock.toml"
            command=[sys.executable,"-S","-B","-m","packreceipt","pip-local-lock-rebase",
                        str(root),str(original),str(dest),"--require-lock-sha256",sha(raw)]
            result=subprocess.run(command,capture_output=True)
            self.assertEqual(result.returncode,0,result.stderr)
            self.assertIn(b'path = "../pkg"',dest.read_bytes())
            saved=dest.read_bytes()
            result=subprocess.run(command,capture_output=True)
            self.assertEqual(result.returncode,2,result.stderr)
            self.assertEqual(dest.read_bytes(),saved)
            self.assertEqual(original.read_bytes(),raw)
