import importlib.metadata
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from packreceipt import __version__
from scripts.build_release import release_files

ROOT = Path(__file__).resolve().parents[1]


class ReleaseSetTest(unittest.TestCase):
    def test_real_same_version_mixed_builds(self):
        try:
            if int(importlib.metadata.version("setuptools").split(".")[0]) < 77:
                self.skipTest("requires setuptools>=77")
            importlib.metadata.version("wheel")
        except importlib.metadata.PackageNotFoundError:
            self.skipTest("optional wheel dependencies")
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            builds = []
            for label in ("approved", "changed"):
                source = root / label
                for path in release_files():
                    dest = source / path.relative_to(ROOT)
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(path, dest)
                if label == "changed":
                    p = source / "packreceipt/core.py"
                    with p.open("ab") as stream:
                        stream.write(b"\n# fictional alternate build\n")
                dist, out = root / f"{label}-dist", root / f"{label}-wheel"
                out.mkdir()
                subprocess.run([sys.executable, "scripts/build_release.py", "--out-dir", str(dist)], cwd=source,
                               check=True, capture_output=True, timeout=120)
                subprocess.run([sys.executable, "scripts/build_wheel.py", "--out-dir", str(out),
                                "--source-date-epoch", "1700000000"], cwd=source,
                               check=True, capture_output=True, timeout=120)
                wheel, = list(out.glob("*.whl"))
                builds.append((dist / f"packreceipt-{__version__}.pyz",
                               dist / f"packreceipt-{__version__}.zip", wheel))
            good, stale = builds
            saved = {p: p.read_bytes() for p in (*good, *stale)}
            self.assertEqual(good[2].name, stale[2].name)
            for inputs, exits, expected in (
                    (good, 0, [True, True, True, True]),
                    ((good[0], good[1], stale[2]), 1, [True, True, False, True]),
                    ((stale[0], good[1], good[2]), 1, [False, False, True, True]),
                    (stale, 1, [False, False, False, True])):
                cmd = [sys.executable, "scripts/release_set_review.py", "--zipapp", str(inputs[0]),
                       "--bundle", str(inputs[1]), "--wheel", str(inputs[2])]
                r = subprocess.run(cmd, cwd=root / "approved", capture_output=True, timeout=120)
                self.assertEqual(r.returncode, exits, r.stderr)
                result = json.loads(r.stdout)
                self.assertEqual([result["checks"][k]["matched"] for k in
                                  ("zipapp", "source_bundle", "wheel_package", "wheel_record")], expected)
            self.assertEqual(saved, {p: p.read_bytes() for p in saved})
            invalid = root / "invalid.pyz"
            invalid.write_bytes(b"not a zipapp")
            r = subprocess.run([sys.executable, "scripts/release_set_review.py",
                                "--zipapp", str(invalid), "--bundle", str(good[1]),
                                "--wheel", str(good[2])], cwd=root / "approved",
                               capture_output=True, timeout=120)
            self.assertEqual(r.returncode, 2, r.stderr)
            self.assertEqual(r.stdout, b"")


if __name__ == "__main__":
    unittest.main()
