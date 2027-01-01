"""Actual Poetry commands on invented local packages only, never install a project."""
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from poetry_extra_roster import review
import tomllib

def run(root, spelling):
    root.mkdir()
    for pkg in ("fixturefirst","fixturelater"):
        d=root/pkg
        (d/pkg).mkdir(parents=True)
        (d/pkg/"__init__.py").write_text('"""Invented local package."""\n')
        (d/"pyproject.toml").write_text(f'[project]\nname="{pkg}"\nversion="1.0.0"\nrequires-python=">=3.10"\n[build-system]\nrequires=["poetry-core"]\nbuild-backend="poetry.core.masonry.api"\n')
    demo=root/"demo";demo.mkdir()
    file=demo/"pyproject.toml"
    file.write_text('[project]\nname="fixtureproject"\nversion="1.0.0"\nrequires-python=">=3.10"\n[project.optional-dependencies]\ndev_tools=["fixturefirst @ '+(root/"fixturefirst").as_uri()+'"]\n[tool.poetry]\npackage-mode=false\n')
    env=os.environ.copy()
    env.update(POETRY_CACHE_DIR=str(root/"cache"),POETRY_CONFIG_DIR=str(root/"config"),
               POETRY_DATA_DIR=str(root/"data"),POETRY_VIRTUALENVS_CREATE="false",POETRY_KEYRING_ENABLED="false")
    def invoke(*args):
        r=subprocess.run([sys.executable,"-m","poetry",*args,"--no-interaction"],
                         cwd=demo,env=env,capture_output=True,text=True,timeout=30)
        if r.returncode:raise RuntimeError(r.stderr)
    def inspect():
        source=file.read_bytes();lock=(demo/"poetry.lock").read_bytes()
        result=review(source,lock,hashlib.sha256(source).hexdigest())
        return {"matched":result["matched"],"rows":result["extras"],
                "locked_members":tomllib.loads(lock.decode())["extras"]}
    invoke("add","../fixturelater","--optional",spelling,"--lock")
    first=inspect()
    invoke("lock")
    second=inspect()
    return {"requested":spelling,"after_add":first,"after_lock":second}

if __name__=="__main__":
    with tempfile.TemporaryDirectory() as td:
        rows=[run(Path(td)/str(i),name) for i,name in enumerate(("dev_tools","dev-tools","DEV_TOOLS","dev.tools"))]
    print(json.dumps({"poetry":importlib.metadata.version("poetry"),"cases":rows},sort_keys=True,indent=2))
