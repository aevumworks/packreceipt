"""Exercise an installed wheel from outside its source checkout."""
import hashlib
import json
from importlib.resources import files
import os
from pathlib import Path
import subprocess
import sys
import sysconfig
from tempfile import TemporaryDirectory


def main():
    entry = Path(sysconfig.get_path("scripts")) / ("packreceipt.exe" if os.name == "nt" else "packreceipt")
    with TemporaryDirectory() as tmp:
        p = Path(tmp)
        source = p / "交付资料"
        source.mkdir()
        (source / "图纸.txt").write_text("first",encoding="utf-8")
        (source / "note.txt").write_text("stable",encoding="utf-8")
        receipt = p / "receipt.json"
        def run(args, expected=0, prefix=None):
            proc = subprocess.run((prefix or [str(entry)])+args,cwd=p,
                                  capture_output=True, text=True, encoding="utf-8", errors="replace",
                                  env=os.environ|{"PYTHONIOENCODING":"utf-8"})
            if proc.returncode!=expected:
                raise RuntimeError(f"unexpected exit {proc.returncode}: {proc.stderr}")
            return proc.stdout
        print(run(["--version"]).strip())
        # The newly installed entry point and isolated module path must
        # both provide the same synthetic demo without writing into cwd.
        original_members = set(p.iterdir())
        demo = run(["demo"])
        isolated = run(["demo"],prefix=[sys.executable,"-I","-m","packreceipt"])
        result = json.loads(demo)
        if (demo != isolated or not result.get("demo_ok") or not result.get("sender_unchanged")
                or [case["exit"] for case in result["cases"]] != [0,1,1]
                or set(p.iterdir()) != original_members):
            raise RuntimeError("installed demo does not match isolated module evidence")
        print("installed demo: exact output agreement, no user files")
        approved=p/"approved config.json"
        candidate=p/"candidate config.json"
        approved.write_bytes(b'{"eos_token_id":[2,4]}')
        candidate.write_bytes(b'{"eos_token_id":2}')
        pin=hashlib.sha256(approved.read_bytes()).hexdigest()
        args=["generation-stop-review",str(approved),str(candidate),"--require-approved-sha256",pin]
        assert json.loads(run(args,expected=1))["missing_ids"]==[4]
        candidate.write_bytes(b'{"eos_token_id":[4,2]}')
        assert json.loads(run(args))["matched"]
        run(args[:-1]+["0"*64],expected=2)
        assert hashlib.sha256(approved.read_bytes()).hexdigest()==pin
        print("installed generation-stop-review: exit 0/1/2, approval unchanged")

        run(["scan",str(source),"--out",str(receipt)])
        original = receipt.read_bytes()
        if json.loads(run(["windows-names", str(receipt)]))["review_count"] != 0:
            raise RuntimeError("unexpected name review finding")
        # Manifest-only control; do not create reserved names on the host.
        unsafe = json.loads(original)
        unsafe["files"][0]["path"] = "NUL.txt"
        control = p / "policy-control.json"
        control.write_text(json.dumps(unsafe), encoding="utf-8")
        if json.loads(run(["windows-names", str(control)], expected=1))["review_count"] != 1:
            raise RuntimeError("missing name review finding")
        control.write_text("invalid JSON", encoding="utf-8")
        run(["windows-names", str(control)], expected=2)
        if receipt.read_bytes() != original:
            raise RuntimeError("name review changed input")
        print("installed windows-names: exit 0/1/2, receipt unchanged")
        ok = p / "ok.html"
        run(["verify",str(receipt),str(source),"--html",str(ok),"--lang","zh"],
            prefix=[sys.executable,"-I","-m","packreceipt"])
        # Verify actual installed parser and forced-output protection,
        # not just source tests. All fixtures belong to this temp directory.
        duplicate = p / "duplicate.json"
        duplicate.write_text(receipt.read_text(encoding="utf-8").replace(
            '"files":', '"files": [], "files":', 1), encoding="utf-8")
        ambiguous_html = p / "ambiguous.html"
        run(["verify", str(duplicate), str(source), "--html", str(ambiguous_html)], expected=2)
        if ambiguous_html.exists():
            raise RuntimeError("duplicate manifest produced a report")
        print("installed duplicate manifest: exit 2, no report")
        linked_out = p / "linked-output.json"
        source_file = source / "图纸.txt"
        before = source_file.read_bytes()
        try:
            os.link(source_file, linked_out)
        except OSError as exc:
            print(f"installed hardlink control unavailable: {exc.__class__.__name__}")
        else:
            run(["scan", str(source), "--out", str(linked_out), "--force"], expected=2)
            if source_file.read_bytes() != before or linked_out.read_bytes() != before:
                raise RuntimeError("installed force modified linked input")
            print("installed hardlink output: exit 2, source unchanged")
        (source/"图纸.txt").write_text("second",encoding="utf-8")
        html,report=p/"changed.html",p/"changed.json"
        run(["verify",str(receipt),str(source),"--html",str(html),"--json",str(report),
             "--lang","zh","--changes-only"],expected=1)
        body=html.read_text(encoding="utf-8")
        for name in ("report.css","report.js"):
            resource=files("packreceipt").joinpath(name).read_text(encoding="utf-8")
            if resource.strip() not in body:
                raise RuntimeError("missing embedded report resource: "+name)
        counts=json.loads(report.read_text(encoding="utf-8"))["counts"]
        if counts["modified"]!=1 or counts["unchanged"]!=1 or "图纸.txt" not in body:
            raise RuntimeError("unexpected verification result")
        print("installed console, Unicode paths, embedded CSS/JS, identical and changed cases OK")


if __name__=="__main__":
    main()
