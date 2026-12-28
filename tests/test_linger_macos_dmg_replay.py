import hashlib
import io
from pathlib import Path
import tarfile
import tempfile
import unittest
from examples.linger_macos_dmg_replay import listing_sizes,tar_members,pinned


def listing(path,size="4",mode="-rw-r--r--",stream="-"):
    return f"Path = {path}\nFolder = -\nSize = {size}\nMode = {mode}\nAlternate Stream = {stream}\n"


class SelectedDmgMembersTests(unittest.TestCase):
    def test_external_listing_exact_ordinary_members_only(self):
        p="Volume 1/App.app/Contents/Info.plist"
        self.assertEqual(listing_sizes(listing(p),[p]),{p:4})
        for text in (listing(p)+"\n"+listing(p),listing(p,size="999999999"),listing(p,mode="lrwxrwxrwx"),
                     listing(p,stream="+"),listing(p.lower())):
            with self.assertRaises(ValueError):listing_sizes(text,[p])

    def test_tar_selected_ordinary_bytes_and_duplicate_refusal(self):
        with tempfile.TemporaryDirectory() as tmp:
            file=Path(tmp)/"x.tar.gz"
            name="App.app/Contents/Info.plist"
            def write(count):
                with tarfile.open(file,"w:gz") as f:
                    for _ in range(count):
                        i=tarfile.TarInfo(name);i.size=4;f.addfile(i,io.BytesIO(b"data"))
            write(1)
            self.assertEqual(tar_members(file,[name]),{name:(4,hashlib.sha256(b"data").hexdigest())})
            self.assertEqual(pinned(file,hashlib.sha256(file.read_bytes()).hexdigest(),10000),file.resolve())
            with self.assertRaises(ValueError):pinned(file,"0"*64,10000)
            write(2)
            with self.assertRaises(ValueError):tar_members(file,[name])
