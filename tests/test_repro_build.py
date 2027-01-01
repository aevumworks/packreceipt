import os
from packreceipt import __version__
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile

ROOT = Path(__file__).resolve().parents[1]
FILES = (f"packreceipt-{__version__}.pyz", f"packreceipt-{__version__}.zip", "SHA256SUMS.txt")


class ReproBuildTest(unittest.TestCase):
    @unittest.skipUnless((ROOT / ".git").exists() and shutil.which("git"),
                         "requires a Git checkout; extracted source bundle has no Git index")
    def test_release_manifest_tracks_intended_source_scope(self):
        root_files = {"README.md", "README.zh-CN.md", "REFERENCE.md", "REFERENCE.zh-CN.md", "LICENSE", "CHANGELOG.md",
                      "pyproject.toml", "RELEASE-FILES.txt"}
        roots = {"packreceipt", "scripts", "tests", "examples", "docs"}
        tracked = subprocess.check_output(["git", "ls-files", "-z"], cwd=ROOT)
        names = tracked.decode("utf-8").rstrip("\0").split("\0")
        expected = {n for n in names if n in root_files or n.split("/")[0] in roots}
        declared = (ROOT / "RELEASE-FILES.txt").read_text(encoding="utf-8").splitlines()
        self.assertEqual(len(declared), len(set(declared)))
        self.assertEqual(set(declared), expected)

    @unittest.skipUnless((ROOT / ".git").exists() and shutil.which("git"),
                         "requires a Git checkout; extracted source bundle has no Git index")
    def test_release_checkout_line_endings(self):
        manifest = (ROOT / "RELEASE-FILES.txt").read_text(encoding="utf-8").splitlines()
        requested = ("\0".join(manifest) + "\0").encode("utf-8")
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            builds = []
            for i, autocrlf in enumerate(("false", "true", "input")):
                checkout, dist = root / f"checkout-{i}", root / f"dist-{i}"
                checkout.mkdir()
                subprocess.run([
                    "git", "-c", f"core.autocrlf={autocrlf}", "-c", "core.eol=lf",
                    "checkout-index", f"--prefix={checkout.as_posix()}/", "--stdin", "-z",
                ], cwd=ROOT, input=requested, capture_output=True, check=True, timeout=120)
                # Compare every approved member, including binary fixtures and
                # specifically byte-pinned source snapshots, before executing.
                for name in manifest:
                    self.assertEqual((checkout / name).read_bytes(), (ROOT / name).read_bytes(), name)
                subprocess.run([sys.executable, "-B", "scripts/build_release.py",
                                "--out-dir", str(dist)], cwd=checkout,
                               check=True, capture_output=True, timeout=120)
                app = dist / FILES[0]
                demo = subprocess.check_output(
                    [sys.executable, "-I", "-S", str(app), "demo"], cwd=root, timeout=120)
                self.assertTrue(json.loads(demo)["demo_ok"])
                builds.append([ (dist / name).read_bytes() for name in FILES ])
            self.assertEqual(builds[0], builds[1])
            self.assertEqual(builds[0], builds[2])

    def test_staged_wheel_excludes_untracked_module(self):
        import importlib.metadata as metadata
        try:
            version=metadata.version("setuptools")
            metadata.version("wheel")
            if int(version.split(".")[0])<77:
                self.skipTest("requires setuptools>=77")
        except metadata.PackageNotFoundError:
            self.skipTest("optional wheel build dependencies")
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);source=root/"source";out=root/"wheel";out.mkdir()
            shutil.copytree(ROOT,source,ignore=shutil.ignore_patterns(
                ".git","dist","__pycache__","*.pyc","build","*.egg-info",".venv"))
            (source/"packreceipt"/"local_marker.py").write_text("# synthetic local-only module")
            subprocess.run([sys.executable,"scripts/build_wheel.py","--out-dir",str(out)],
                           cwd=source,check=True,capture_output=True,timeout=120)
            wheels=list(out.glob("*.whl"));self.assertEqual(len(wheels),1)
            expected={n for n in (source/"RELEASE-FILES.txt").read_text(encoding="utf-8").splitlines()
                      if n.startswith("packreceipt/")}
            with zipfile.ZipFile(wheels[0]) as archive:
                actual={n for n in archive.namelist() if n.startswith("packreceipt/")}
                self.assertEqual(actual,expected)
                self.assertNotIn("packreceipt/local_marker.py",actual)
                for name in expected:
                    self.assertEqual(archive.read(name),(source/name).read_bytes())

    def test_explicit_wheel_epoch_same_bytes_and_preflight(self):
        import importlib.metadata as metadata
        try:
            if int(metadata.version("setuptools").split(".")[0]) < 77:
                self.skipTest("requires setuptools>=77")
            metadata.version("wheel")
        except metadata.PackageNotFoundError:
            self.skipTest("optional wheel build dependencies")
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            builds = []
            for i, stamp in enumerate((1700000000, 1760000000)):
                source, out = root / f"checkout-{i}", root / f"wheel-{i}"
                shutil.copytree(ROOT, source, ignore=shutil.ignore_patterns(
                    ".git", "dist", "__pycache__", "*.pyc", "build", "*.egg-info", ".venv"))
                out.mkdir()
                for path in source.rglob("*"):
                    if path.is_file():
                        os.utime(path, (stamp, stamp))
                cmd = [sys.executable, "scripts/build_wheel.py", "--out-dir", str(out),
                       "--source-date-epoch"]
                # The explicit epoch must override inconsistent ambient values.
                env = dict(os.environ, SOURCE_DATE_EPOCH=str(stamp))
                for invalid in ("315532799", "4354819200"):
                    proc = subprocess.run(cmd + [invalid], cwd=source, env=env, capture_output=True)
                    self.assertEqual(proc.returncode, 2, proc.stderr)
                    self.assertEqual(list(out.iterdir()), [])
                subprocess.run(cmd + ["1700000001"], cwd=source, env=env,
                               check=True, capture_output=True, timeout=120)
                wheel, = list(out.glob("*.whl"))
                with zipfile.ZipFile(wheel) as archive:
                    self.assertTrue(all(info.date_time == (2023, 11, 14, 22, 13, 20)
                                        for info in archive.infolist()))
                builds.append(wheel.read_bytes())
            self.assertEqual(builds[0], builds[1])
            target = root / "installed"
            subprocess.run([sys.executable, "-m", "pip", "install", "--no-index", "--no-deps",
                            "--target", str(target), str(wheel)], check=True, capture_output=True,
                           timeout=120)
            command = [sys.executable, "-I", "-c",
                       "import sys; sys.path.insert(0,sys.argv[1]); sys.argv=['packreceipt','demo']; "
                       "from packreceipt.__main__ import main; raise SystemExit(main())", str(target)]
            output = subprocess.check_output(command, cwd=root, timeout=120)
            self.assertTrue(json.loads(output)["demo_ok"])


    def test_builder_refuses_existing_directory_and_supports_fresh_output(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);source=root/"source"
            shutil.copytree(ROOT, source, ignore=shutil.ignore_patterns(
                ".git", "dist", "__pycache__", "*.pyc", "build", "*.egg-info", ".venv"))
            dist=source/"dist"
            dist.mkdir()
            for name in FILES:
                (dist/name).write_bytes(b"previous synthetic artifact")
            before={name:(dist/name).read_bytes() for name in FILES}
            command=[sys.executable,"scripts/build_release.py"]
            result=subprocess.run(command,cwd=source,capture_output=True)
            self.assertEqual(result.returncode,2,result.stderr)
            self.assertEqual({name:(dist/name).read_bytes() for name in FILES},before)
            empty=root/"empty"
            empty.mkdir()
            result=subprocess.run(command+["--out-dir",str(empty)],cwd=source,capture_output=True)
            self.assertEqual(result.returncode,2,result.stderr)
            self.assertEqual(list(empty.iterdir()),[])
            fresh=root/"fresh"
            subprocess.run(command+["--out-dir",str(fresh)],cwd=source,check=True,capture_output=True)
            initial={name:(fresh/name).read_bytes() for name in FILES}
            result=subprocess.run(command+["--out-dir",str(fresh)],cwd=source,capture_output=True)
            self.assertEqual(result.returncode,2,result.stderr)
            self.assertEqual({name:(fresh/name).read_bytes() for name in FILES},initial)
            second=root/"second"
            subprocess.run(command+["--out-dir",str(second)],cwd=source,check=True,capture_output=True)
            self.assertEqual({name:(second/name).read_bytes() for name in FILES},initial)

    def test_checkout_mtime_independent_and_app_runs(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)
            builds=[]
            for i, stamp in enumerate((1700000000,1760000000)):
                target=root/f"checkout-{i}"
                shutil.copytree(ROOT,target,ignore=shutil.ignore_patterns(".git","dist","__pycache__","*.pyc","build","*.egg-info",".venv"))
                if i:
                    # Only invented local files; this control simulates a developer
                    # having run a demo and created an untracked package note.
                    (target/"examples"/"demo").mkdir(exist_ok=True)
                    (target/"examples"/"demo"/"local-fixture.txt").write_text("synthetic local-only data")
                    (target/"packreceipt"/"local-fixture.txt").write_text("synthetic local-only data")
                for path in target.rglob("*"):
                    if path.is_file():
                        os.utime(path,(stamp,stamp))
                subprocess.run([sys.executable,"scripts/build_release.py"],cwd=target,check=True,capture_output=True)
                builds.append(target/"dist")
            for name in FILES:
                self.assertEqual((builds[0]/name).read_bytes(),(builds[1]/name).read_bytes(),name)
            with zipfile.ZipFile(builds[0]/FILES[0]) as archive:
                self.assertIn("__main__.py",archive.namelist())
                self.assertIn("packreceipt/portability.py",archive.namelist())
                self.assertTrue(all(info.date_time==(1980,1,1,0,0,0) for info in archive.infolist()))
            with zipfile.ZipFile(builds[1]/FILES[1]) as archive:
                manifest=(ROOT/"RELEASE-FILES.txt").read_text(encoding="utf-8").splitlines()
                prefix=f"packreceipt-{__version__}/"
                self.assertEqual(set(archive.namelist()),
                                 {prefix+name for name in manifest}|{prefix+FILES[0]})
                self.assertFalse(any("local-fixture" in n for n in archive.namelist()))
            with zipfile.ZipFile(builds[1]/FILES[0]) as archive:
                self.assertFalse(any("local-fixture" in n for n in archive.namelist()))
            # Rebuild independently from the actual source archive. Read known
            # declared paths only; no Git checkout or generated demo is needed.
            extracted=root/"extracted-source"
            with zipfile.ZipFile(builds[0]/FILES[1]) as archive:
                for name in manifest:
                    p=extracted/name
                    p.parent.mkdir(parents=True, exist_ok=True)
                    p.write_bytes(archive.read(prefix+name))
            self.assertFalse((extracted/".git").exists())
            subprocess.run([sys.executable,"scripts/build_release.py"],cwd=extracted,
                           check=True,capture_output=True)
            for name in FILES:
                self.assertEqual((builds[0]/name).read_bytes(),(extracted/"dist"/name).read_bytes(),name)
            source=root/"delivery";source.mkdir();(source/"note.txt").write_text("fixture",encoding="utf-8")
            (source/"Straße.txt").write_text("original", encoding="utf-8")
            receipt=root/"receipt.json"
            app=builds[0]/FILES[0]
            prefix=[sys.executable, "-I", str(app)]
            # Keep the development half of the version capability replay
            # in offline CI; the fixed release artifact is fetched separately.
            from examples.preview_capability_replay import replay
            compatibility=replay(None,app)["development"]
            self.assertEqual(compatibility["exit_codes"]["duplicate_manifest"],2)
            self.assertEqual(compatibility["exit_codes"]["approved_manifest_pin"],0)
            # The install-free onboarding runs the actual portable CLI from
            # an unrelated directory, without touching that directory.
            before_demo = set(root.iterdir())
            first = subprocess.check_output(prefix+["demo"], cwd=root)
            second = subprocess.check_output(prefix+["demo"], cwd=root)
            self.assertEqual(first,second)
            replay = json.loads(first)
            self.assertTrue(replay["demo_ok"])
            self.assertTrue(replay["sender_unchanged"])
            self.assertEqual([c["exit"] for c in replay["cases"]],[0,1,1])
            self.assertEqual(replay["cases"][1]["counts"]["modified"],1)
            self.assertEqual(replay["cases"][2]["counts"]["removed"],1)
            self.assertEqual(set(root.iterdir()),before_demo)
            subprocess.run(prefix+["scan",str(source),"--out",str(receipt)],
                           cwd=root,check=True,capture_output=True)
            subprocess.run(prefix+["verify",str(receipt),str(source),"--html",str(root/"verify.html")],
                           cwd=root,check=True,capture_output=True)
            # Run both new protections through the built portable app.
            duplicate=root/"duplicate.json"
            duplicate.write_text(receipt.read_text(encoding="utf-8").replace(
                '"files":', '"files": [], "files":', 1), encoding="utf-8")
            rejected=root/"rejected.html"
            proc=subprocess.run(prefix+["verify",str(duplicate),str(source),"--html",str(rejected)],
                                cwd=root,capture_output=True)
            self.assertEqual(proc.returncode,2,proc.stderr)
            self.assertFalse(rejected.exists())
            alias=root/"linked-output.json"
            original=(source/"note.txt").read_bytes()
            try:
                os.link(source/"note.txt",alias)
            except OSError:
                # The source-level regression has its own explicit filesystem skip.
                pass
            else:
                proc=subprocess.run(prefix+["scan",str(source),"--out",str(alias),"--force"],
                                    cwd=root,capture_output=True)
                self.assertEqual(proc.returncode,2,proc.stderr)
                self.assertEqual((source/"note.txt").read_bytes(),original)
                self.assertEqual(alias.read_bytes(),original)
            (source/"Straße.txt").write_text("revised", encoding="utf-8")
            compact=root/"compact.html"
            complete=root/"complete.json"
            proc=subprocess.run(prefix+["verify",str(receipt),str(source),"--html",str(compact),
                                       "--json",str(complete),"--changes-only"],
                                cwd=root,capture_output=True)
            self.assertEqual(proc.returncode,1,proc.stderr)
            html=compact.read_text(encoding="utf-8")
            self.assertEqual(html.count('class="file-row '),1)
            self.assertIn('data-search-original="Straße.txt Straße.txt"',html)
            self.assertIn('data-search="strasse.txt strasse.txt"',html)
            report=json.loads(complete.read_text(encoding="utf-8"))
            self.assertEqual(report["counts"]["unchanged"],1)
            self.assertEqual(report["counts"]["modified"],1)
            self.assertEqual(len(report["files"]),2)


if __name__=="__main__":
    unittest.main()
