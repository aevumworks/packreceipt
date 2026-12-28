"""Trusted-source GitHub composite action adapter for the existing verify CLI."""
import os
from pathlib import Path,PurePosixPath
import re
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from packreceipt.__main__ import main as verify_cli

def path_in_workspace(root,value):
    path=PurePosixPath(value)
    if not value or len(value)>4096 or "\0" in value or "\\" in value or ":" in value or path.is_absolute() or path.as_posix()!=value or not path.parts or any(p in (".","..") or p.casefold()==".git" or p.endswith((" ",".")) for p in path.parts):
        raise ValueError("ordinary workspace-relative path required")
    current=root
    for part in path.parts:
        current=current/part
        if current.is_symlink() or (hasattr(current,"is_junction") and current.is_junction()):
            raise ValueError("linked action path")
    if not current.resolve().is_relative_to(root):
        raise ValueError("path escapes workspace")
    return current

def run(env):
    try:
        root=Path(env["GITHUB_WORKSPACE"]).resolve(strict=True)
        if not root.is_dir():raise ValueError("workspace unavailable")
        manifest,folder,html,json_out=[path_in_workspace(root,env[k]) for k in ("PACK_MANIFEST","PACK_FOLDER","PACK_HTML","PACK_JSON")]
        pin=env["PACK_MANIFEST_PIN"]
        if not re.fullmatch("[0-9a-f]{64}",pin):raise ValueError("independent manifest SHA256 required")
        if not manifest.is_file() or not folder.is_dir():raise ValueError("manifest or delivery missing")
        code=verify_cli(["verify",str(manifest),str(folder),"--require-manifest-sha256",pin,
                         "--html",str(html),"--json",str(json_out)])
    except (OSError,ValueError,KeyError):
        print("PackReceipt action: unavailable or invalid inputs",file=sys.stderr)
        code=2
    if code not in (0,1,2):code=2
    try:
        with Path(env["GITHUB_OUTPUT"]).open("a",encoding="utf8") as f:
            f.write(f"exit-code={code}\nverdict={ {0:'matched',1:'differs',2:'unavailable'}[code]}\n")
    except (OSError,KeyError):
        print("PackReceipt action: runner output unavailable",file=sys.stderr)
        return 2
    return code

if __name__=="__main__":raise SystemExit(run(os.environ))
