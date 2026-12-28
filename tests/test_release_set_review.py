import importlib.metadata
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile
from examples.wheel_tag_replay import write_variant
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
                    (good, 0, [True, True, True, True, True, True]),
                    ((good[0], good[1], stale[2]), 1, [True, True, False, True, True, True]),
                    ((stale[0], good[1], good[2]), 1, [False, False, True, True, True, True]),
                    (stale, 1, [False, False, False, True, True, True])):
                cmd = [sys.executable, "scripts/release_set_review.py", "--zipapp", str(inputs[0]),
                       "--bundle", str(inputs[1]), "--wheel", str(inputs[2])]
                r = subprocess.run(cmd, cwd=root / "approved", capture_output=True, timeout=120)
                self.assertEqual(r.returncode, exits, r.stderr)
                result = json.loads(r.stdout)
                self.assertEqual([result["checks"][k]["matched"] for k in
                                  ("zipapp", "source_bundle", "wheel_package", "wheel_record", "wheel_console_scripts", "wheel_compatibility")], expected)
            # Same package bytes and valid RECORD; only project.scripts changes.
            bad_src=root/"wrong-entry"
            shutil.copytree(root/"approved",bad_src)
            project=bad_src/"pyproject.toml"
            text=project.read_text(encoding="utf-8")
            self.assertIn('packreceipt = "packreceipt.__main__:main"',text)
            project.write_text(text.replace('packreceipt = "packreceipt.__main__:main"',
                                           'packreceipt = "packreceipt.__main__:demo"'),encoding="utf-8")
            wrong_out=root/"wrong-direct";wrong_out.mkdir()
            subprocess.run([sys.executable,"-m","pip","wheel","--no-index","--no-deps","--no-build-isolation",
                            "--wheel-dir",str(wrong_out),str(bad_src)],
                           check=True,capture_output=True,timeout=120)
            wrong_wheel,=wrong_out.glob("*.whl")
            cmd=[sys.executable,"scripts/release_set_review.py","--zipapp",str(good[0]),
                 "--bundle",str(good[1]),"--wheel",str(wrong_wheel)]
            r=subprocess.run(cmd,cwd=root/"approved",capture_output=True,timeout=120)
            self.assertEqual(r.returncode,1,r.stderr)
            result=json.loads(r.stdout)
            self.assertEqual([result["checks"][k]["matched"] for k in
                              ("zipapp","source_bundle","wheel_package","wheel_record","wheel_console_scripts", "wheel_compatibility")],
                             [True,True,True,True,False,True])
            self.assertEqual(result["checks"]["wheel_console_scripts"]["entries"],{"packreceipt":"target_changed"})
            blocked=root/"wrong-staged";blocked.mkdir()
            r=subprocess.run([sys.executable,"scripts/build_wheel.py","--out-dir",str(blocked)],
                             cwd=bad_src,capture_output=True,timeout=120)
            self.assertEqual(r.returncode,2,r.stderr)
            self.assertEqual(list(blocked.iterdir()),[])
            print(json.dumps({"wrong_entry_previous_checks_match":4,"entrypoint_check_matches":False,
                              "staged_builder_exit":r.returncode,"emitted_wheels":0}))
            # Real approved wheel; change only declared tag/purelib and rehash RECORD.
            with zipfile.ZipFile(good[2]) as archive:
                parts={n:archive.read(n) for n in archive.namelist()}
            member,=[n for n in parts if n.endswith(".dist-info/WHEEL")]
            record,=[n for n in parts if n.endswith(".dist-info/RECORD")]
            for label,old,new in (
                    ("tag",b"Tag: py3-none-any",b"Tag: cp39-cp39-win_amd64"),
                    ("pure",b"Root-Is-Purelib: true",b"Root-Is-Purelib: false")):
                self.assertIn(old,parts[member])
                folder=root/label;folder.mkdir()
                altered=folder/good[2].name
                write_variant(altered,{**parts,member:parts[member].replace(old,new)},record)
                r=subprocess.run([sys.executable,"scripts/release_set_review.py","--zipapp",str(good[0]),
                                  "--bundle",str(good[1]),"--wheel",str(altered)],
                                 cwd=root/"approved",capture_output=True,timeout=120)
                self.assertEqual(r.returncode,1,r.stderr)
                checks=json.loads(r.stdout)["checks"]
                self.assertTrue(all(v["matched"] for k,v in checks.items() if k!="wheel_compatibility"))
                self.assertFalse(checks["wheel_compatibility"]["matched"])
            # Same code, entry points, tags and a freshly repaired RECORD do not
            # imply the approved installation dependencies or Python floor.
            meta,=[n for n in parts if n.endswith(".dist-info/METADATA")]
            line=b"Requires-Python: >=3.10"
            self.assertIn(line,parts[meta])
            for label,replacement,expected_install in (
                    ("requires-python",b"Requires-Python: >=99",1),
                    ("requires-dist",line+b"\nRequires-Dist: receipt-fixture-missing==0.0.1",1),
                    ("provides-extra",line+b"\nProvides-Extra: phantom",0)):
                folder=root/label;folder.mkdir()
                altered=folder/good[2].name
                write_variant(altered,{**parts,meta:parts[meta].replace(line,replacement)},record)
                r=subprocess.run([sys.executable,"scripts/release_set_review.py","--zipapp",str(good[0]),
                                  "--bundle",str(good[1]),"--wheel",str(altered)],
                                 cwd=root/"approved",capture_output=True,timeout=120)
                self.assertEqual(r.returncode,1,r.stderr)
                checks=json.loads(r.stdout)["checks"]
                self.assertTrue(all(v["matched"] for k,v in checks.items() if k!="wheel_dependencies"))
                self.assertFalse(checks["wheel_dependencies"]["matched"])
                install=subprocess.run([sys.executable,"-m","pip","install","--no-index",
                                        "--disable-pip-version-check","--target",str(folder/"installed"),
                                        str(altered)],cwd=root,capture_output=True,timeout=120)
                self.assertEqual(install.returncode,expected_install,install.stderr)
            wrong_dependency_src=root/"wrong-dependency-source"
            shutil.copytree(root/"approved",wrong_dependency_src)
            project=wrong_dependency_src/"pyproject.toml"
            text=project.read_text(encoding="utf-8")
            self.assertIn('dependencies = []',text)
            project.write_text(text.replace('dependencies = []',
                               'dependencies = ["receipt-fixture-missing==0.0.1"]'),encoding="utf-8")
            dependency_blocked=root/"dependency-staged";dependency_blocked.mkdir()
            r=subprocess.run([sys.executable,"scripts/build_wheel.py","--out-dir",str(dependency_blocked)],
                             cwd=wrong_dependency_src,capture_output=True,timeout=120)
            self.assertEqual(r.returncode,2,r.stderr)
            self.assertEqual(list(dependency_blocked.iterdir()),[])
            print(json.dumps({"dependency_variants_rejected":3,"prior_checks_matched":6,
                              "native_install_exits":[1,1,0],"staged_builder_exit":r.returncode}))
            # Installer-visible identity can differ even with all seven prior checks green.
            # Native setuptools uses host-dependent line endings. Select the
            # actual physical header delimiter rather than silently mutating nothing.
            eol=b"\r\n" if b"\r\n" in parts[meta] else b"\n"
            name_line=b"Name: packreceipt"+eol
            version_line=f"Version: {__version__}".encode()+eol
            self.assertIn(name_line,parts[meta])
            self.assertIn(version_line,parts[meta])
            identity_cases=(
                ("identity-name",good[2].name,parts[meta].replace(name_line,b"Name: receipt-mistaken"+eol),"metadata_name_matches"),
                ("identity-version",good[2].name,parts[meta].replace(version_line,b"Version: 9.9.9"+eol),"metadata_version_matches"),
                ("identity-filename",good[2].name.replace(__version__,"9.9.9"),parts[meta],"filename_matches"),
                ("identity-duplicate",good[2].name,parts[meta].replace(name_line,name_line+b"Name: receipt-mistaken"+eol),"metadata_name_matches"),
            )
            identity_outcomes=[]
            for label,filename,metadata,failed_field in identity_cases:
                folder=root/label;folder.mkdir()
                altered=folder/filename
                self.assertTrue(filename!=good[2].name or metadata!=parts[meta],label)
                write_variant(altered,{**parts,meta:metadata},record)
                r=subprocess.run([sys.executable,"scripts/release_set_review.py","--zipapp",str(good[0]),
                                  "--bundle",str(good[1]),"--wheel",str(altered)],
                                 cwd=root/"approved",capture_output=True,timeout=120)
                self.assertEqual(r.returncode,1,r.stderr)
                checks=json.loads(r.stdout)["checks"]
                self.assertTrue(all(v["matched"] for k,v in checks.items() if k!="wheel_identity"))
                self.assertFalse(checks["wheel_identity"]["matched"])
                self.assertFalse(checks["wheel_identity"][failed_field])
                install=subprocess.run([sys.executable,"-m","pip","install","--no-index",
                                        "--disable-pip-version-check","--target",str(folder/"installed"),
                                        str(altered)],cwd=root,capture_output=True,timeout=120)
                # A stricter future pip may reject earlier. The receipt must refuse either way.
                observed=None
                if install.returncode==0:
                    probe=subprocess.run([sys.executable,"-I","-c",
                        "import importlib.metadata as m,json,sys; d,=m.distributions(path=[sys.argv[1]]); "
                        "sys.path.insert(0,sys.argv[1]); import packreceipt; "
                        "print(json.dumps([d.metadata.get_all('Name'),d.version,packreceipt.__version__]))",
                        str(folder/"installed")],cwd=root,capture_output=True,check=True,timeout=30)
                    observed=json.loads(probe.stdout)
                    self.assertEqual(observed[2],__version__)
                    if label=="identity-version":self.assertEqual(observed[1],"9.9.9")
                    if label=="identity-duplicate":self.assertEqual(observed[0],["packreceipt","receipt-mistaken"])
                identity_outcomes.append([label,install.returncode,observed])
            print(json.dumps({"identity_variants_rejected":4,"prior_checks_matched":7,
                              "native_install_outcomes":identity_outcomes}))
            # Intercept only the wheel produced by a genuine staged build, before inspection.
            # A fresh valid RECORD makes this a declaration failure rather than corruption.
            driver=root/"approved"/"tag_test_driver.py"
            driver.write_text("""
import pathlib, subprocess, sys, zipfile
from examples.wheel_tag_replay import write_variant
sys.path.insert(0, "scripts")
import build_wheel
actual_run=subprocess.run
def run(command, **kwargs):
    result=actual_run(command, **kwargs)
    wheel,=pathlib.Path(command[command.index("-w")+1]).glob("*.whl")
    with zipfile.ZipFile(wheel) as archive:
        parts={n:archive.read(n) for n in archive.namelist()}
    member,=[n for n in parts if n.endswith(".dist-info/WHEEL")]
    record,=[n for n in parts if n.endswith(".dist-info/RECORD")]
    assert b"Tag: py3-none-any" in parts[member]
    parts[member]=parts[member].replace(b"Tag: py3-none-any",b"Tag: cp39-cp39-win_amd64")
    write_variant(wheel,parts,record)
    return result
build_wheel.subprocess.run=run
try:
    build_wheel.build(pathlib.Path(sys.argv[1]))
except ValueError as exc:
    if str(exc)!="generated wheel compatibility declarations disagree with universal pure-wheel policy":
        raise
    raise SystemExit(2)
raise AssertionError("altered wheel escaped compatibility inspection")
""",encoding="utf-8")
            tag_blocked=root/"tag-staged";tag_blocked.mkdir()
            r=subprocess.run([sys.executable,str(driver),str(tag_blocked)],cwd=root/"approved",
                             capture_output=True,timeout=120)
            self.assertEqual(r.returncode,2,r.stderr)
            self.assertEqual(list(tag_blocked.iterdir()),[])
            print(json.dumps({"incompatible_tag_previous_checks_match":5,"compatibility_check_matches":False,
                              "staged_builder_exit":r.returncode,"emitted_wheels":0}))
            # Reuse the native build interception for a metadata-only identity mutation.
            identity_driver=root/"approved"/"identity_test_driver.py"
            identity_driver.write_text(driver.read_text(encoding="utf-8")
                .replace('member,=[n for n in parts if n.endswith(".dist-info/WHEEL")]',
                         'member,=[n for n in parts if n.endswith(".dist-info/METADATA")]')
                .replace('assert b"Tag: py3-none-any" in parts[member]',
                         'assert b"Name: packreceipt" in parts[member]')
                .replace('b"Tag: py3-none-any",b"Tag: cp39-cp39-win_amd64"',
                         'b"Name: packreceipt",b"Name: receipt-mistaken"')
                .replace("generated wheel compatibility declarations disagree with universal pure-wheel policy",
                         "generated wheel identity disagrees with approved source"),encoding="utf-8")
            identity_blocked=root/"identity-staged";identity_blocked.mkdir()
            r=subprocess.run([sys.executable,str(identity_driver),str(identity_blocked)],
                             cwd=root/"approved",capture_output=True,timeout=120)
            self.assertEqual(r.returncode,2,r.stderr)
            self.assertEqual(list(identity_blocked.iterdir()),[])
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
