import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from examples.epub_w3c_navigation_scope import ROSTER, read_pinned


class W3CNavigationScopeTest(unittest.TestCase):
    def test_pinned_roster_is_only_the_nine_navigation_fixtures(self):
        roster=json.loads(ROSTER.read_text())
        self.assertEqual(roster["revision"],"dbbe050e4c68311514fbd36bf513376598747e0b")
        rows=roster["files"]
        self.assertEqual(len(rows),55)
        self.assertEqual(len({x["path"] for x in rows}),55)
        self.assertEqual(sum(x["size"] for x in rows),507474)
        self.assertEqual(len({x["path"].split("/")[1] for x in rows}),9)
        self.assertTrue(all(x["path"].startswith("tests/nav-") for x in rows))
        self.assertTrue(all(Path(x["path"]).suffix in {".xhtml",".opf",".xml",".jpg",""} for x in rows))

    def test_pinned_bytes_reject_substitution_and_link(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            p=root/"tests/nav-example/EPUB/one.xhtml"
            p.parent.mkdir(parents=True)
            data=b"fictional content"
            p.write_bytes(data)
            row={"path":p.relative_to(root).as_posix(),"size":len(data),
                 "sha256":hashlib.sha256(data).hexdigest(),
                 "git_blob":hashlib.sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()}
            self.assertEqual(read_pinned(root,[row]),{"nav-example":{"EPUB/one.xhtml":data}})
            p.write_bytes(b"x"*len(data))
            with self.assertRaisesRegex(ValueError,"digest mismatch"):
                read_pinned(root,[row])
            p.write_bytes(data)
            with self.assertRaisesRegex(ValueError,"Git blob mismatch"):
                read_pinned(root,[{**row,"git_blob":"0"*40}])
            p.unlink()
            with self.assertRaisesRegex(ValueError,"size mismatch"):
                read_pinned(root,[row])
            target=root/"outside"
            target.write_bytes(data)
            try:
                p.symlink_to(target)
            except OSError:
                return  # platform may deny creating symlinks; digest controls still ran
            with self.assertRaisesRegex(ValueError,"linked fixture"):
                read_pinned(root,[row])
