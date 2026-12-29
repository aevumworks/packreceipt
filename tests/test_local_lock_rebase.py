import tempfile,unittest
from pathlib import Path
from packreceipt.local_lock_rebase import rebase
from packreceipt.local_lock_review import sha,roster
class LocalRebaseTests(unittest.TestCase):
    def test_candidate_locations_and_exclusivity(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t);(root/"pkg").mkdir();(root/"app"/"locks").mkdir(parents=True)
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
