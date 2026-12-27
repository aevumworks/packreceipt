import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from packreceipt.pip_plan_review import observed_plan,approved_contract,review
from examples.pip_plan_replay import replay

ROOT=Path(__file__).resolve().parents[1]
SHA="a"*64


def row(name="Demo_One",version="1.0",digest=SHA,url="file:///private/fixture.whl"):
    return {"metadata":{"name":name,"version":version},"download_info":{"url":url,
        "archive_info":{"hashes":{"sha256":digest},"hash":"sha256="+digest}}}


class PipPlanTests(unittest.TestCase):
    def test_invalid_and_exact_projection(self):
        report={"version":"1","install":[row()]}
        self.assertEqual(observed_plan(report),{"demo-one":{"version":"1.0","sha256":SHA}})
        for invalid in ({"version":"2","install":[row()]},{"version":"1","install":[row(),row("demo-one")]},
                        {"version":"1","install":[row(url="https://example.invalid/pkg.tar.gz")]},
                        {"version":"1","install":[row(digest="wrong")]},
                        {"version":"1","install":[{"metadata":{"name":"demo","version":"1.0"},
                            "download_info":{"url":"file:///tmp/fixture.whl","archive_info":{"hashes":{"sha256":SHA},"hash":"sha256="+"b"*64}}}]}):
            with self.assertRaises(ValueError):observed_plan(invalid)
        with self.assertRaises(ValueError):approved_contract({"Demo_One":{"version":"1.0","sha256":SHA}})
        with TemporaryDirectory() as tmp:
            root=Path(tmp);a=root/"approved.json";b=root/"report.json"
            a.write_text(json.dumps({"demo-one":{"version":"1.0","sha256":SHA}}),encoding="utf8")
            b.write_text(json.dumps(report),encoding="utf8");pin=hashlib.sha256(a.read_bytes()).hexdigest()
            cmd=[sys.executable,"-S","-B","-m","packreceipt","pip-plan-review",str(a),str(b),"--require-contract-sha256",pin]
            run=subprocess.run(cmd,cwd=ROOT,capture_output=True,timeout=20)
            self.assertEqual(run.returncode,0,run.stderr);self.assertNotIn(b"private",run.stdout)
            self.assertTrue(json.loads(run.stdout)["matched"])
            cmd[-1]="0"*64
            self.assertEqual(subprocess.run(cmd,cwd=ROOT,capture_output=True,timeout=20).returncode,2)
            b.write_text('{"version":"1","version":"1","install":[]}',encoding="utf8")
            with self.assertRaises(ValueError):review(a,b)

    @unittest.skipUnless(importlib.util.find_spec("pip"),"optional native pip required")
    def test_actual_offline_plans(self):
        data=replay()
        self.assertEqual(data["cases"]["approved"]["matched"],True)
        self.assertEqual(data["cases"]["substitute"]["version_changed"],[])
        self.assertEqual(data["cases"]["substitute"]["sha256_changed"],["packreceipt-demo-dep"])
        self.assertEqual(data["cases"]["missing"]["missing"],["packreceipt-demo-dep"])
        self.assertEqual(data,json.loads((ROOT/"examples/pip-plan-observed.json").read_text()))

    def test_wheelhouse_conjunction_and_flat_scope(self):
        from packreceipt.pip_plan_review import wheelhouse_review
        with TemporaryDirectory() as tmp:
            root=Path(tmp);folder=root/"wheelhouse";folder.mkdir()
            path=folder/"demo_one-1.0-py3-none-any.whl";path.write_bytes(b"synthetic known bytes")
            digest=hashlib.sha256(path.read_bytes()).hexdigest()
            expected={"demo-one":{"version":"1.0","sha256":digest}}
            a=root/"approved.json";b=root/"plan.json"
            a.write_text(json.dumps(expected),encoding="utf8")
            b.write_text(json.dumps({"version":"1","install":[row(digest="b"*64,url="file:///private/demo_one-1.0-py3-none-any.whl")]}),encoding="utf8")
            result=review(a,b,wheelhouse=folder)
            self.assertFalse(result["plan_matched"]);self.assertTrue(result["wheelhouse"]["matched"]);self.assertFalse(result["matched"])
            other=folder/"notes.txt";other.write_text("unrelated")
            with self.assertRaises(ValueError):wheelhouse_review(expected,folder)
            other.unlink()
            sub=folder/"unrelated";sub.mkdir()
            with self.assertRaises(ValueError):wheelhouse_review(expected,folder)
            sub.rmdir()
            link=folder/"other-1.0-py3-none-any.whl"
            try:link.symlink_to(path)
            except (OSError,NotImplementedError):pass
            else:
                with self.assertRaises(ValueError):wheelhouse_review(expected,folder)

    @unittest.skipUnless(importlib.util.find_spec("pip"),"optional native pip required")
    def test_actual_offline_download_and_post_plan_controls(self):
        from examples.pip_wheelhouse_replay import replay as wheelhouse_replay
        data=wheelhouse_replay()
        self.assertEqual(data,json.loads((ROOT/"examples/pip-wheelhouse-observed.json").read_text()))
        self.assertEqual(sum(row["matched"] for row in data["cases"].values()),1)
        self.assertTrue(all(row["plan_matched"] for row in data["cases"].values()))

    def test_pip_lock_pin_and_exclusive_output(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp);a=root/"approved.json";out=root/"requirements.txt"
            data={"z-package":{"version":"2.0rc1","sha256":"b"*64},"a-package":{"version":"1.0+local","sha256":SHA}}
            a.write_text(json.dumps(data),encoding="utf8")
            pin=hashlib.sha256(a.read_bytes()).hexdigest()
            cmd=[sys.executable,"-S","-B","-m","packreceipt","pip-lock",str(a),"--require-contract-sha256",pin,"--out",str(out)]
            r=subprocess.run(cmd,cwd=ROOT,capture_output=True,timeout=20)
            self.assertEqual(r.returncode,0,r.stderr)
            expected=f"a-package==1.0+local --hash=sha256:{SHA}\nz-package==2.0rc1 --hash=sha256:{'b'*64}\n".encode()
            self.assertEqual(out.read_bytes(),expected)
            self.assertEqual(json.loads(r.stdout)["requirements_sha256"],hashlib.sha256(expected).hexdigest())
            self.assertEqual(subprocess.run(cmd,cwd=ROOT,capture_output=True,timeout=20).returncode,2)
            self.assertEqual(out.read_bytes(),expected)
            command=cmd.copy();bad=root/"invalid.txt";command[-1]=str(bad);command[command.index(pin)]="0"*64
            self.assertEqual(subprocess.run(command,cwd=ROOT,capture_output=True,timeout=20).returncode,2)
            self.assertFalse(bad.exists())
            data["a-package"]["version"]="not-a-version";a.write_text(json.dumps(data),encoding="utf8")
            command[command.index("0"*64)]=hashlib.sha256(a.read_bytes()).hexdigest()
            self.assertEqual(subprocess.run(command,cwd=ROOT,capture_output=True,timeout=20).returncode,2)
            self.assertFalse(bad.exists())

    @unittest.skipUnless(importlib.util.find_spec("pip"),"optional native pip required")
    def test_actual_hash_enforcement(self):
        from examples.pip_lock_replay import replay as lock_replay
        data=lock_replay()
        self.assertEqual(data,json.loads((ROOT/"examples/pip-lock-observed.json").read_text()))
        self.assertTrue(data["cases"]["approved"]["pip_accepted"])
        self.assertFalse(data["cases"]["substitute"]["pip_accepted"])
        self.assertTrue(data["cases"]["extra_unselected"]["pip_accepted"])
        self.assertFalse(data["cases"]["extra_unselected"]["inventory_matches"])
