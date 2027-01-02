"""Read actual native uv catalog commands offline, without any Python installation."""
import argparse,json,subprocess,tempfile
from pathlib import Path
from packreceipt.uv_python_candidate import candidate

CASES=[
("3",[3],"cpython","default","linux","x86_64","gnu"),
("3.12",[3,12],"cpython","default","linux","x86_64","gnu"),
("3.16",[3,16],"cpython","default","linux","x86_64","gnu"),
("3.15.2",[3,15,2],"cpython","default","linux","x86_64","gnu"),
("cpython@3.15t",[3,15],"cpython","freethreaded","linux","x86_64","gnu"),
("pypy@3.12",[3,12],"pypy","default","linux","x86_64","gnu"),
("3",[3],"cpython","default","windows","x86_64","none"),
("3",[3],"cpython","default","macos","aarch64","none"),
("3",[3],"cpython","default","linux","aarch64","musl"),
("3",[3],"cpython","default","windows","aarch64","none"),
]
def replay(exe):
    records=[]
    with tempfile.TemporaryDirectory() as d:
        for request,prefix,impl,variant,os,arch,libc in CASES:
            policy=dict(implementation=impl,variant=variant,os=os,arch=arch,libc=libc,version_prefix=prefix)
            p=subprocess.run([exe,"--offline","--no-config","--cache-dir",str(Path(d)/"cache"),"python","list",request,"--only-downloads","--all-platforms","--all-arches","--output-format","json"],cwd=d,capture_output=True,check=True)
            rows=json.loads(p.stdout)
            result=candidate(rows,policy)
            # A second explicit stable policy calculation, independent from candidate sorting.
            stable=[r for r in rows if all(r[k]==policy[k] for k in ('implementation','variant','os','arch','libc'))
                    and all(x.isdigit() for x in r['version'].split('.')) and [int(x) for x in r['version'].split('.')][:len(prefix)]==prefix]
            target=max(stable,key=lambda r:tuple(map(int,r['version'].split('.')))) if stable else None
            if result['selected']!=(None if target is None else {k:target[k] for k in ('key','version','url')}):raise ValueError('independent selector disagreement')
            records.append({"request":request,"policy":policy,"catalog_rows":len(rows),"first_key":rows[0]['key'] if rows else None,
                            **result})
    version=subprocess.check_output([exe,"--version"],text=True).split()[:2]
    return {"uv_version":" ".join(version),"records":records,"python_installed":False,"network_used":False}
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("uv");a=p.parse_args()
    print(json.dumps(replay(a.uv),sort_keys=True,indent=2))
