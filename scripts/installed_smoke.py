"""Exercise an installed wheel from outside its source checkout."""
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
        run(["scan",str(source),"--out",str(receipt)])
        ok = p / "ok.html"
        run(["verify",str(receipt),str(source),"--html",str(ok),"--lang","zh"],
            prefix=[sys.executable,"-I","-m","packreceipt"])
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
