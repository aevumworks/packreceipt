"""Independent synthetic controls for strict unsigned SHA-2 wheel RECORD."""
import base64
import csv
import hashlib
import importlib.metadata
import io
import stat
import tempfile
from pathlib import Path
import unittest
from zipfile import ZipFile, ZipInfo

from scripts.wheel_record import review


class WheelRecordTest(unittest.TestCase):
    def test_exact_record_coverage_and_bytes(self):
        member = "fixture/data.txt"
        record = "fixture-0.0.1.dist-info/RECORD"
        payload = b"controlled fixture"
        digest = "sha256=" + base64.urlsafe_b64encode(hashlib.sha256(payload).digest()).decode().rstrip("=")
        good = [member, digest, str(len(payload))]
        self_row = [record, "", ""]
        cases = [
            ([good, self_row], None),
            ([self_row], "not_in_record"),
            ([good, good, self_row], "duplicate_record"),
            ([[member, "sha256=bad", good[2]], self_row], "wrong_or_unsupported_hash"),
            ([[member, digest, "0"], self_row], "wrong_size"),
            ([good, [record, digest, "0"]], "invalid_self_record"),
            ([good, self_row, ["absent", digest, "0"]], "not_in_archive"),
        ]
        for rows, status in cases:
            with self.subTest(status=status):
                text = io.StringIO(newline="")
                csv.writer(text).writerows(rows)
                binary = io.BytesIO()
                with ZipFile(binary, "w") as archive:
                    archive.writestr(member, payload)
                    archive.writestr(record, text.getvalue())
                raw = binary.getvalue()
                with ZipFile(binary) as archive:
                    self.assertIsNone(archive.testzip())
                    result = review(archive)
                self.assertEqual(result["matched"], status is None)
                self.assertEqual([a["status"] for a in result["issues"]], [] if status is None else [status])
                self.assertEqual(binary.getvalue(), raw)

    def test_directory_entries_do_not_weaken_file_coverage(self):
        record="fixture-1.0.dist-info/RECORD"
        payload=b"file bytes"
        digest="sha256="+base64.urlsafe_b64encode(hashlib.sha256(payload).digest()).decode().rstrip("=")
        def archive(extra, rows=None):
            result=io.BytesIO()
            text=io.StringIO(newline="")
            csv.writer(text).writerows(rows if rows is not None else
                                        [["pkg/data.txt",digest,str(len(payload))],[record,"",""]])
            with ZipFile(result,"w") as z:
                z.writestr("pkg/data.txt",payload)
                z.writestr(record,text.getvalue())
                for member, data in extra:z.writestr(member,data)
            return ZipFile(result)
        with archive([("pkg/",b""),("fixture-1.0.dist-info/",b"")]) as z:
            out=review(z)
            self.assertTrue(out["matched"])
            self.assertEqual((out["archive_members"],out["directory_entries"],out["distinct_record_rows"]),(2,2,2))
        with archive([("pkg/",b"")],[[record,"",""]]) as z:
            self.assertEqual(review(z)["issues"],[{"path":"pkg/data.txt","status":"not_in_record"}])
        with archive([("pkg/",b"")],[["pkg/data.txt",digest,str(len(payload))],[record,"",""],["pkg/","",""]]) as z:
            self.assertEqual(review(z)["issues"],[{"path":"pkg/","status":"not_in_archive"}])
        fake_dir=ZipInfo("other/");fake_dir.create_system=3
        fake_dir.external_attr=(stat.S_IFREG|0o644)<<16
        symlink=ZipInfo("sym");symlink.create_system=3;symlink.external_attr=(stat.S_IFLNK|0o777)<<16
        for extras in ([("pkg/",b"nonempty")], [("pkg",b"file")],
                       [("pkg/data.txt/",b"")], [("pkg/data.txt/other",b"x")],
                       [("../bad/",b"")], [("pkg//bad/",b"")], [("C:/bad/",b"")],
                       [(fake_dir,b"")], [(symlink,b"path")]):
            with self.subTest(extras=extras), archive(extras) as z:
                with self.assertRaises(ValueError):review(z)
        import warnings
        with warnings.catch_warnings():
            warnings.simplefilter("ignore",UserWarning)
            with archive([("pkg/",b""),("pkg/",b"")]) as z:
                with self.assertRaises(ValueError):review(z)

    def test_native_wheelfile_strong_hashes_and_negative_controls(self):
        try:
            from wheel.wheelfile import WheelFile, WheelError
        except ImportError:
            self.skipTest("optional independent wheel verifier")
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"fixture-1.0-py3-none-any.whl"
            record="fixture-1.0.dist-info/RECORD"
            parts={"fixture/__init__.py":b"# harmless fixture\n",
                   "fixture-1.0.dist-info/WHEEL":b"Wheel-Version: 1.0\nRoot-Is-Purelib: true\nTag: py3-none-any\n"}
            outcomes=[]
            for algorithm, corrupt, wrong_size, expected in (
                    ("sha256",False,False,True),("sha384",False,False,True),
                    ("sha512",False,False,True),("mixed",False,False,True),
                    ("sha512",True,False,False),("sha384",False,True,False),
                    ("sha1",False,False,False),("md5",False,False,False),
                    ("sha224",False,False,False)):
                text=io.StringIO(newline="")
                writer=csv.writer(text)
                with ZipFile(path,"w") as z:
                    for i,(name, data) in enumerate(parts.items()):
                        a=("sha384","sha512")[i] if algorithm=="mixed" else algorithm
                        h=hashlib.new(a,data+b"altered" if corrupt and i==0 else data).digest()
                        digest=a+"="+base64.urlsafe_b64encode(h).decode().rstrip("=")
                        writer.writerow([name,digest,str(len(data)+(1 if wrong_size and i==0 else 0))])
                        z.writestr(name,data)
                    writer.writerow([record,"",""]);z.writestr(record,text.getvalue())
                with ZipFile(path) as z:observed=review(z)
                self.assertEqual(observed["matched"],expected)
                try:
                    with WheelFile(path,"r") as z:
                        for name in parts:self.assertEqual(z.read(name),parts[name])
                    native=True
                except WheelError:native=False
                if algorithm in {"sha256","sha384","sha512","mixed"} and not wrong_size:
                    self.assertEqual(native,not corrupt)
                if algorithm in {"sha1","md5"}:self.assertFalse(native)
                if importlib.metadata.version("wheel")=="0.48.0" and (wrong_size or algorithm=="sha224"):
                    self.assertTrue(native)
                outcomes.append((algorithm,corrupt,wrong_size,native,observed["matched"]))
            print("wheel native comparison",importlib.metadata.version("wheel"),outcomes)


if __name__ == "__main__":
    unittest.main()
