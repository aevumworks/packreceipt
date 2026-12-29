"""Actual wheel build/install/discovery for fictional plugin declarations only."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from packreceipt.wheel_plugin_review import review
from packreceipt.wheel_set_spread_review import review as ownership

GROUP="receipt_fixture.plugins"
PACKAGE="""[build-system]
requires=["setuptools","wheel"]
build-backend="setuptools.build_meta"
[project]
name="{name}"
version="0.0.1"
[project.entry-points."{group}"]
lookup="{name}:lookup"
[tool.setuptools]
packages=["{name}"]
"""


def replay():
    with TemporaryDirectory(prefix="plugin-roster-") as folder:
        root=Path(folder)
        env={**os.environ,"PIP_NO_INDEX":"1","PIP_DISABLE_PIP_VERSION_CHECK":"1","PYTHONNOUSERSITE":"1"}
        def run(cmd,**kwargs):
            return subprocess.run([sys.executable,*cmd],capture_output=True,text=True,timeout=60,env=env,**kwargs)
        def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()
        wheels={};installed={}
        for name,group,answer in (("receiptalpha",GROUP,"ALPHA"),("receiptbeta",GROUP,"BETA"),("receiptother","other_fixture.plugins","OTHER")):
            source=root/name/"source";package=source/name;package.mkdir(parents=True)
            (package/"__init__.py").write_text(f"def lookup():\n    return {answer!r}\n",encoding="utf8")
            (source/"pyproject.toml").write_text(PACKAGE.format(name=name,group=group),encoding="utf8")
            output=root/name/"output";output.mkdir()
            build=run(["-m","pip","wheel","--no-index","--no-deps","--no-build-isolation","-w",str(output),str(source)])
            if build.returncode:raise ValueError(build.stderr)
            wheel,=output.glob("*.whl")
            target=root/name/"installed"
            result=run(["-m","pip","install","--no-index","--no-deps","--target",str(target),str(wheel)])
            if result.returncode:raise ValueError(result.stderr)
            wheels[name]=wheel;installed[name]=target
        discover=r"""
import importlib.metadata as m,sys,json
paths=sys.argv[1:]
# Only our invented local targets participate, and only invented code is loaded.
sys.path[:0]=paths
eps=[e for d in m.distributions(path=paths) for e in d.entry_points if e.group=='receipt_fixture.plugins' and e.name=='lookup']
print(json.dumps({'count':len(eps),'first':eps[0].load()(),'targets':[e.value for e in eps]}))
"""
        rows=[]
        for label,order in (("different_group",["receiptalpha","receiptother"]),
                            ("collision_alpha_first",["receiptalpha","receiptbeta"]),
                            ("collision_beta_first",["receiptbeta","receiptalpha"])):
            selected=[wheels[n] for n in order]
            pins={w.name:digest(w) for w in selected}
            contract={"group":GROUP,"wheels":pins,"entries":{"lookup":{
                "wheel":wheels["receiptalpha"].name,"target":"receiptalpha:lookup"}}}
            raw=json.dumps(contract,sort_keys=True).encode()
            pin=hashlib.sha256(raw).hexdigest()
            contract_file=root/"approved.json";contract_file.write_bytes(raw)
            receipt=review(selected,raw,pin)
            projection=ownership(selected,expected_sha256=pins)
            observed=run(["-I","-S","-B","-c",discover,*[str(installed[n]) for n in order]])
            if observed.returncode:raise ValueError(observed.stderr)
            cli=run(["-B","-m","packreceipt","wheel-plugin-review",str(contract_file),
                     *map(str,selected),"--require-contract-sha256",pin])
            native=json.loads(observed.stdout);expected=(label=="different_group")
            if (receipt["matched"]!=expected or cli.returncode!=int(not expected)
                    or json.loads(cli.stdout)!=receipt or not projection["matched"]
                    or native["count"]!=(1 if expected else 2)):
                raise ValueError("native plugin control differs")
            rows.append({"case":label,"record_matches":receipt["record_matches"],
                         "library_ownership_matches":projection["matched"],"plugin_roster_matches":receipt["matched"],
                         "plugin_status":receipt["entries"]["lookup"]["status"],"native":native,
                         "cli_exit":cli.returncode,"inputs_unchanged":all(digest(w)==pins[w.name] for w in selected)})
        if [r["native"]["first"] for r in rows]!=["ALPHA","ALPHA","BETA"]:
            raise ValueError("first-match selection order differs")
        return rows

if __name__=="__main__":print(json.dumps(replay(),sort_keys=True,indent=2))
