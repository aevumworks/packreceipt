"""Check exact media identification contract against generated archive fixtures."""
import hashlib
from pathlib import Path
import tempfile
import unittest
import zipfile

from examples.epub_mimetype_replay import CASES, generate
from examples.epub_mimetype_review import main, review


class EpubMimeReviewTest(unittest.TestCase):
    def test_packaging_cases(self):
        expected = {
            "baseline": [],
            "reordered": ["mimetype_not_first"],
            "deflated_mimetype": ["mimetype_not_stored"],
            "mimetype_extra": ["mimetype_extra_field"],
        }
        with tempfile.TemporaryDirectory() as directory:
            for case in CASES:
                with self.subTest(case=case):
                    path = Path(directory) / f"{case}.epub"
                    generate(path, case)
                    before = hashlib.sha256(path.read_bytes()).digest()
                    self.assertEqual(review(path), expected[case])
                    self.assertEqual(hashlib.sha256(path.read_bytes()).digest(), before)

    def test_content_and_absent(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "fixture.epub"
            for name, value, expected in (
                ("mimetype", b"application/epub+ZIP", "mimetype_content_mismatch"),
                ("mimetype", b"application/epub+zip\n", "mimetype_content_mismatch"),
                ("other", b"application/epub+zip", "missing_mimetype"),
            ):
                with zipfile.ZipFile(path, "w") as archive:
                    archive.writestr(name, value)
                self.assertEqual(review(path), [expected])

    def test_unavailable(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "not.epub"
            path.write_bytes(b"ordinary text")
            self.assertEqual(main([str(path)]), 2)


if __name__ == "__main__":
    unittest.main()
