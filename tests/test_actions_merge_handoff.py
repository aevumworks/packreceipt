"""Local oracle controls; not a substitute for the hosted action replay."""
import contextlib
import io
from pathlib import Path
import shutil
import tempfile
import unittest

from examples.actions_merge_handoff import PAYLOAD, prepare, verify


class ArtifactMergeHandoffTest(unittest.TestCase):
    def test_namespace_receipt_detects_flattened_output(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "fixture"
            with contextlib.redirect_stdout(io.StringIO()):
                prepare(root)
                shutil.copytree(root/"stage", root/"separate")
                (root/"merged").mkdir()
                for data in [*PAYLOAD.values(), b"unexpected merged bytes"]:
                    (root/"merged"/"report.json").write_bytes(data)
                    # Fresh output paths: PackReceipt never overwrites reports.
                    for name in ("separate", "merged"):
                        for ext in (".html", ".json"):
                            (root/(name+ext)).unlink(missing_ok=True)
                    verify(root, "success")
                (root/"separate.html").unlink()
                (root/"separate.json").unlink()
                verify(root, "failure")


if __name__ == "__main__":
    unittest.main()
