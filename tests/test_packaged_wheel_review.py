"""Confirm source, portable and actually installed commands use the same receipt."""
import hashlib
import base64
import importlib.metadata
import io
import tarfile
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest
import zipfile

from examples.wheel_tag_replay import write_variant
from packreceipt import __version__


ROOT=Path(__file__).resolve().parents[1]


class PackagedWheelReview(unittest.TestCase):
    def test_actual_source_zipapp_installed_receipts(self):
        try:
            if int(importlib.metadata.version("setuptools").split(".")[0]) < 77:
                self.skipTest("requires setuptools>=77")
            importlib.metadata.version("wheel")
        except importlib.metadata.PackageNotFoundError:
            self.skipTest("optional native build dependencies")
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            folder=root/"中文 空格";folder.mkdir()
            record="fixture-1.0.dist-info/RECORD"
            metadata="fixture-1.0.dist-info/WHEEL"
            source={"fixture/__init__.py":b"# benign fixture\n",
                    metadata:b"Wheel-Version: 1.0\nRoot-Is-Purelib: true\nTag: py3-none-any\n",
                    "fixture-1.0.dist-info/entry_points.txt":b"[console_scripts]\nfixture=fixture:approved\n",
                    record:b""}
            approved=folder/"fixture-1.0-py3-none-any.whl"
            write_variant(approved,source,record)
            alternate=root/"alternate";alternate.mkdir()
            wrong=alternate/approved.name
            write_variant(wrong,{**source,metadata:source[metadata].replace(b"py3-none-any",b"cp39-cp39-win_amd64")},record)
            contract=root/"contract.json"
            contract.write_text(json.dumps({"fixture":"fixture:approved"}),encoding="utf-8")
            wrong_contract=root/"wrong.json"
            wrong_contract.write_text(json.dumps({"fixture":"fixture:other"}),encoding="utf-8")
            corrupt_dir=root/"corrupt";corrupt_dir.mkdir()
            corrupt=corrupt_dir/approved.name
            with zipfile.ZipFile(approved) as src, zipfile.ZipFile(corrupt,"w") as dst:
                for n in src.namelist():
                    dst.writestr(n,b"wrong" if n=="fixture/__init__.py" else src.read(n))
            invalid=root/"invalid.whl";invalid.write_bytes(b"not a wheel")
            dist=root/"dist";wheel_dir=root/"wheel";wheel_dir.mkdir()
            subprocess.run([sys.executable,"scripts/build_release.py","--out-dir",str(dist)],
                           cwd=ROOT,check=True,capture_output=True,timeout=120)
            subprocess.run([sys.executable,"scripts/build_wheel.py","--out-dir",str(wheel_dir)],
                           cwd=ROOT,check=True,capture_output=True,timeout=120)
            installed=root/"installed"
            wheel,=wheel_dir.glob("*.whl")
            subprocess.run([sys.executable,"-m","pip","install","--no-index","--no-deps",
                            "--target",str(installed),str(wheel)],cwd=root,check=True,capture_output=True,timeout=120)
            prefixes=[([sys.executable,"-S","-B","-m","packreceipt"],ROOT),
                      ([sys.executable,"-I",str(dist/f"packreceipt-{__version__}.pyz")],root),
                      ([sys.executable,"-I","-B","-c",
                        "import sys; sys.path.insert(0,sys.argv.pop(1)); from packreceipt.__main__ import main; raise SystemExit(main())",
                        str(installed)],root)]
            # Required data files are independent of the wheel's own metadata.
            resource_contract=root/"required resources 中文.json"
            resource_payload=source["fixture/__init__.py"]
            resource_contract.write_text(json.dumps({"fixture/__init__.py":hashlib.sha256(resource_payload).hexdigest()}),encoding="utf-8")
            resource_pin=hashlib.sha256(resource_contract.read_bytes()).hexdigest()
            for path,expected,pin in ((approved,0,resource_pin),(corrupt,1,resource_pin),(approved,2,"0"*64)):
                outputs=[]
                for prefix,cwd in prefixes:
                    proc=subprocess.run(prefix+["wheel-resource-review",str(path),str(resource_contract),"--require-contract-sha256",pin],cwd=cwd,capture_output=True,timeout=60)
                    self.assertEqual(proc.returncode,expected,proc.stderr)
                    outputs.append(proc.stdout)
                self.assertEqual(outputs[0],outputs[1]);self.assertEqual(outputs[0],outputs[2])
            print("wheel-resource-review: 9 source/zipapp/installed commands agree")
            # Explicit wheel launcher declarations must survive all delivery forms.
            for path,kind,expected,pin in ((approved,"console",0,hashlib.sha256(approved.read_bytes()).hexdigest()),
                                           (approved,"python-module",1,hashlib.sha256(approved.read_bytes()).hexdigest()),
                                           (corrupt,"console",1,hashlib.sha256(corrupt.read_bytes()).hexdigest()),
                                           (approved,"console",2,"0"*64)):
                outputs=[]
                for prefix,cwd in prefixes:
                    proc=subprocess.run(prefix+["wheel-command-review",str(path),"--kind",kind,"--name","fixture",
                                               "--require-wheel-sha256",pin],cwd=cwd,capture_output=True,timeout=60)
                    self.assertEqual(proc.returncode,expected,proc.stderr)
                    outputs.append(proc.stdout)
                self.assertEqual(outputs[0],outputs[1]);self.assertEqual(outputs[0],outputs[2])
            print("wheel-command-review: 12 source/zipapp/installed commands agree")
            # The local-directory lock command requires stdlib tomllib (3.11+).
            # The same independent contract must be usable after relocation.
            if sys.version_info >= (3,11):
                origin=root/"local workspace";moved=root/"relocated 中文"
                for space in (origin,moved):
                    (space/"locks").mkdir(parents=True)
                    (space/"pkg").mkdir()
                    (space/"pkg"/"payload.py").write_bytes(b"approved content")
                    (space/"locks"/"pylock.toml").write_text(
                        'lock-version="1.0"\ncreated-by="pip"\n'
                        'packages=[{name="demo",directory={path="../pkg"}}]\n',encoding="utf8")
                lock=origin/"locks"/"pylock.toml";lock_pin=hashlib.sha256(lock.read_bytes()).hexdigest()
                compiled=[]
                for j,(prefix,cwd) in enumerate(prefixes):
                    output=root/f"local-contract-{j}.json"
                    proc=subprocess.run(prefix+["pip-local-source-contract",str(origin),str(lock),
                        "--require-lock-sha256",lock_pin,"--out",str(output)],cwd=cwd,capture_output=True,timeout=60)
                    self.assertEqual(proc.returncode,0,proc.stderr)
                    compiled.append((proc.stdout,output.read_bytes()))
                self.assertEqual(compiled[0],compiled[1]);self.assertEqual(compiled[0],compiled[2])
                approval=root/"local-contract-0.json";approval_pin=hashlib.sha256(approval.read_bytes()).hexdigest()
                moved_lock=moved/"locks"/"pylock.toml"
                self.assertEqual(lock.read_bytes(),moved_lock.read_bytes())
                for status,pin in [(0,approval_pin),(1,approval_pin),(2,"0"*64)]:
                    if status==1:(moved/"pkg"/"payload.py").write_bytes(b"changed content")
                    outputs=[]
                    for prefix,cwd in prefixes:
                        proc=subprocess.run(prefix+["pip-local-source-review",str(moved),str(moved_lock),
                            str(approval),"--require-contract-sha256",pin],cwd=cwd,capture_output=True,timeout=60)
                        self.assertEqual(proc.returncode,status,proc.stderr);outputs.append(proc.stdout)
                    self.assertEqual(outputs[0],outputs[1]);self.assertEqual(outputs[0],outputs[2])
                    if status==2:self.assertEqual(outputs[0],b"")
                    else:self.assertEqual(json.loads(outputs[0])["matched"],status==0)
                self.assertEqual(lock.read_bytes(),moved_lock.read_bytes())
                self.assertEqual(approval.read_bytes(),compiled[0][1])
                self.assertEqual((origin/"pkg"/"payload.py").read_bytes(),b"approved content")
                print("local pylock source: 12 source/zipapp/installed commands, relocation and drift agree")

                rebased=[]
                for j,(prefix,cwd) in enumerate(prefixes):
                    dest=origin/f"new lock {j}"/"deep"/"pylock.toml"
                    dest.parent.mkdir(parents=True)
                    def candidate(path,pin):
                        return subprocess.run(prefix+["pip-local-lock-rebase",str(origin),str(lock),
                            str(path),"--require-lock-sha256",pin],cwd=cwd,capture_output=True,timeout=60)
                    proc=candidate(dest,lock_pin)
                    self.assertEqual(proc.returncode,0,proc.stderr)
                    saved=dest.read_bytes()
                    rebased.append((proc.stdout,saved))
                    self.assertIn(b'path = "../../pkg"',saved)
                    incorrect=dest.parent/"other"/"pylock.toml";incorrect.parent.mkdir()
                    outside=root/f"outside-{j}"/"pylock.toml";outside.parent.mkdir()
                    for path,pin in [(dest,lock_pin),(incorrect,"0"*64),
                                     (origin/"pkg"/"pylock.toml",lock_pin),(outside,lock_pin)]:
                        rejected=candidate(path,pin)
                        self.assertEqual(rejected.returncode,2,rejected.stderr)
                        self.assertEqual(rejected.stdout,b"")
                        if path!=dest:self.assertFalse(path.exists())
                    self.assertEqual(dest.read_bytes(),saved)
                    self.assertEqual(hashlib.sha256(lock.read_bytes()).hexdigest(),lock_pin)
                    self.assertEqual((origin/"pkg"/"payload.py").read_bytes(),b"approved content")
                self.assertEqual(rebased[0],rebased[1]);self.assertEqual(rebased[0],rebased[2])
                print("pip-local-lock-rebase: 15 source/zipapp/installed commands; candidates and refusals agree")
            else:
                for prefix,cwd in prefixes:
                    proc=subprocess.run(prefix+["pip-local-lock-rebase","missing","missing","missing",
                        "--require-lock-sha256","0"*64],cwd=cwd,capture_output=True,timeout=60)
                    self.assertEqual(proc.returncode,2,proc.stderr)
                    self.assertNotIn(b"Traceback",proc.stderr)

            cases=[(approved,contract,0),(wrong,contract,1),(approved,wrong_contract,1),
                   (corrupt,contract,1),(invalid,contract,2)]
            original={p:p.read_bytes() for p in (approved,wrong,contract,wrong_contract,corrupt,invalid)}
            for path,policy,status in cases:
                outputs=[]
                for prefix,cwd in prefixes:
                    proc=subprocess.run(prefix+["wheel-review",str(path),"--require-universal",
                                                  "--console-contract",str(policy)],cwd=cwd,timeout=60,capture_output=True)
                    self.assertEqual(proc.returncode,status,proc.stderr)
                    outputs.append(proc.stdout)
                self.assertEqual(outputs[0],outputs[1]);self.assertEqual(outputs[0],outputs[2])
                if status==2:self.assertEqual(outputs[0],b"")
                else:
                    result=json.loads(outputs[0])
                    self.assertEqual(result["artifact_sha256"],hashlib.sha256(original[path]).hexdigest())
                    self.assertEqual(result["matched"],status==0)
                    if path==wrong:
                        self.assertTrue(result["checks"]["record"]["matched"])
                        self.assertFalse(result["checks"]["compatibility"]["matched"])
                    if policy==wrong_contract:
                        self.assertFalse(result["checks"]["console_scripts"]["matched"])
                    if path==corrupt:self.assertFalse(result["checks"]["record"]["matched"])
            self.assertEqual(original,{p:p.read_bytes() for p in original})
            print("wheel-review: 15 source/zipapp/installed commands, exact agreement, zero input modification")

            # Native machine header evidence must also survive the packaged delivery path.
            for label,machine,status in (("elf-x86",62,0),("elf-arm",183,1),("elf-truncated",None,2)):
                directory=root/label;directory.mkdir()
                path=directory/"fixture-1.0-cp312-cp312-manylinux_2_17_x86_64.whl"
                header=bytearray(64);header[:7]=b"\x7fELF\x02\x01\x01"
                struct.pack_into("<H",header,18,machine or 0)
                struct.pack_into("<I",header,20,1);struct.pack_into("<H",header,52,64)
                write_variant(path,{metadata:b"Wheel-Version: 1.0\nRoot-Is-Purelib: false\nTag: cp312-cp312-manylinux_2_17_x86_64\n",
                                    record:b"","fixture/lib.so":bytes(header) if machine is not None else b"\x7fELF"},record)
                before=path.read_bytes();outputs=[]
                for prefix,cwd in prefixes:
                    proc=subprocess.run(prefix+["wheel-review",str(path),"--require-elf64-machine","x86_64"],
                                        cwd=cwd,capture_output=True,timeout=60)
                    self.assertEqual(proc.returncode,status,proc.stderr);outputs.append(proc.stdout)
                self.assertEqual(outputs[0],outputs[1]);self.assertEqual(outputs[0],outputs[2])
                if status==2:self.assertEqual(outputs[0],b"")
                else:self.assertEqual(json.loads(outputs[0])["checks"]["elf64_machine"]["matched"],status==0)
                self.assertEqual(path.read_bytes(),before)
            print("wheel ELF64 review: 9 source/zipapp/installed commands, exact agreement")

            for label,script,status in (("script-unique","Other",0),("script-case-alias","Fixture",1)):
                directory=root/label;directory.mkdir()
                path=directory/approved.name
                write_variant(path,{**source,"fixture-1.0.data/scripts/"+script:b"not executable fixture"},record)
                before=path.read_bytes();outputs=[]
                for prefix,cwd in prefixes:
                    proc=subprocess.run(prefix+["wheel-review",str(path),"--require-posix-script-case-unique"],
                                        cwd=cwd,capture_output=True,timeout=60)
                    self.assertEqual(proc.returncode,status,proc.stderr);outputs.append(proc.stdout)
                self.assertEqual(outputs[0],outputs[1]);self.assertEqual(outputs[0],outputs[2])
                self.assertEqual(json.loads(outputs[0])["checks"]["posix_script_case_unique"]["matched"],status==0)
                self.assertEqual(path.read_bytes(),before)
            print("wheel script case review: 6 source/zipapp/installed controls, exact agreement")

            for label,entry,status in (
                    ("win-launcher-good",b"[console_scripts]\nfixture=fixture:approved\nother=fixture:other\n",0),
                    ("win-launcher-alias",b"[console_scripts]\nfixture=fixture:approved\nfixture.py=fixture:other\n",1)):
                directory=root/label;directory.mkdir()
                path=directory/approved.name
                write_variant(path,{**source,"fixture-1.0.dist-info/entry_points.txt":entry},record)
                before=path.read_bytes();outputs=[]
                for prefix,cwd in prefixes:
                    proc=subprocess.run(prefix+["wheel-review",str(path),"--require-windows-launcher-unique"],
                                        cwd=cwd,capture_output=True,timeout=60)
                    self.assertEqual(proc.returncode,status,proc.stderr);outputs.append(proc.stdout)
                self.assertEqual(outputs[0],outputs[1]);self.assertEqual(outputs[0],outputs[2])
                self.assertEqual(json.loads(outputs[0])["checks"]["windows_launcher_unique"]["matched"],status==0)
                self.assertEqual(path.read_bytes(),before)
            print("wheel Windows launcher review: 6 source/zipapp/installed controls, exact agreement")

            # Projected library collision must be checked by all delivery forms.
            from examples.wheel_spread_replay import wheel as spread_wheel, DIST, DATA, F
            for label,content,status in (("spread-good",{F:b"root",DATA+"purelib/other.txt":b"other"},0),
                                         ("spread-bad",{F:b"root",DATA+"purelib/"+F:b"spread"},1)):
                directory=root/label;directory.mkdir()
                path=directory/(DIST+"-py3-none-any.whl")
                spread_wheel(path,content)
                outputs=[]
                for prefix,cwd in prefixes:
                    proc=subprocess.run(prefix+["wheel-review",str(path),"--require-coinstalled-libs"],cwd=cwd,capture_output=True,timeout=60)
                    self.assertEqual(proc.returncode,status,proc.stderr);outputs.append(proc.stdout)
                self.assertEqual(outputs[0],outputs[1]);self.assertEqual(outputs[0],outputs[2])
                self.assertEqual(json.loads(outputs[0])["matched"],status==0)
            from examples.wheel_set_spread_replay import wheel as set_wheel,A,B,SHARED,spread
            selected=root/"selected wheels";selected.mkdir()
            path_a=set_wheel(selected,A,{SHARED:b"left"})
            for overlap in (False,True):
                path_b=set_wheel(selected,B,{spread(B,SHARED if overlap else "other.txt"):b"right"})
                outputs=[]
                for prefix,cwd in prefixes:
                    proc=subprocess.run(prefix+["wheel-set-review",str(path_a),str(path_b)],cwd=cwd,capture_output=True,timeout=60)
                    self.assertEqual(proc.returncode,int(overlap),proc.stderr);outputs.append(proc.stdout)
                self.assertEqual(outputs[0],outputs[1]);self.assertEqual(outputs[0],outputs[2])
                self.assertEqual(json.loads(outputs[0])["matched"],not overlap)
            from examples.pip_plan_library_replay import report as native_report,sha as wheel_sha
            approved=root/"selection.json";approved.write_text(json.dumps({
                A.replace("_","-"):{"version":"1.0","sha256":wheel_sha(path_a)},
                B.replace("_","-"):{"version":"1.0","sha256":wheel_sha(path_b)}}),encoding="utf8")
            plan=root/"selection-report.json";native_report([path_a,path_b],plan)
            outputs=[]
            for prefix,cwd in prefixes:
                proc=subprocess.run(prefix+["pip-plan-review",str(approved),str(plan),"--require-contract-sha256",wheel_sha(approved),
                    "--wheelhouse",str(selected),"--require-coinstalled-libs"],cwd=cwd,capture_output=True,timeout=60)
                self.assertEqual(proc.returncode,1,proc.stderr);outputs.append(proc.stdout)
            self.assertEqual(outputs[0],outputs[1]);self.assertEqual(outputs[0],outputs[2])
            joined=json.loads(outputs[0]);self.assertTrue(joined["plan_matched"] and joined["wheelhouse"]["matched"])
            self.assertFalse(joined["library_projection"]["matched"])
            from examples.wheel_dependency_replay import wheel as dependency_wheel, APPROVED as dependency_approved
            dep_folder=root/"dependency";dep_folder.mkdir()
            dep_bad_folder=root/"dependency-bad";dep_bad_folder.mkdir()
            dep=dependency_wheel(dep_folder,"packreceipt_demo_app","1.0",
                "Requires-Python: >=3.10\nRequires-Dist: packreceipt_demo_dep==1.0\nProvides-Extra: demo\n")
            dep_bad=dependency_wheel(dep_bad_folder,"packreceipt_demo_app","1.0",
                "Requires-Python: >=3.10\nProvides-Extra: demo\n")
            dep_contract=root/"dep.json";dep_contract.write_text(json.dumps(dependency_approved),encoding="utf8")
            dep_pin=hashlib.sha256(dep_contract.read_bytes()).hexdigest()
            dep_original={p:p.read_bytes() for p in (dep,dep_bad,dep_contract)}
            for path,pin,status in ((dep,dep_pin,0),(dep_bad,dep_pin,1),(dep,"0"*64,2)):
                outputs=[]
                for prefix,cwd in prefixes:
                    proc=subprocess.run(prefix+["wheel-review",str(path),"--dependency-contract",str(dep_contract),
                        "--require-dependency-contract-sha256",pin],cwd=cwd,capture_output=True,timeout=60)
                    self.assertEqual(proc.returncode,status,proc.stderr);outputs.append(proc.stdout)
                self.assertEqual(outputs[0],outputs[1]);self.assertEqual(outputs[0],outputs[2])
                if status==2:self.assertEqual(outputs[0],b"")
                else:self.assertEqual(json.loads(outputs[0])["checks"]["dependencies"]["matched"],status==0)
            self.assertEqual(dep_original,{p:p.read_bytes() for p in dep_original})
            print("wheel dependency review: 9 source/zipapp/installed commands, exact agreement")
            compiled=[]
            for j,(prefix,cwd) in enumerate(prefixes):
                output=root/f"compiled-{j}.json"
                proc=subprocess.run(prefix+["wheel-dependency-contract",str(dep),
                    "--require-approved-sha256",hashlib.sha256(dep_original[dep]).hexdigest(),
                    "--out",str(output)],cwd=cwd,capture_output=True,timeout=60)
                self.assertEqual(proc.returncode,0,proc.stderr)
                self.assertEqual(json.loads(output.read_bytes()),dependency_approved)
                compiled.append((proc.stdout,output.read_bytes()))
            self.assertEqual(compiled[0],compiled[1]);self.assertEqual(compiled[0],compiled[2])
            plan_contract=root/"plan-contract.json";plan=root/"pip-plan.json"
            artifact=hashlib.sha256(dep_original[dep]).hexdigest()
            plan_contract.write_text(json.dumps({"packreceipt-demo-app":{"version":"1.0","sha256":artifact}}),encoding="utf8")
            plan_pin=hashlib.sha256(plan_contract.read_bytes()).hexdigest()
            for digest,status in ((artifact,0),("0"*64,1)):
                plan.write_text(json.dumps({"version":"1","install":[{"metadata":{"name":"packreceipt_demo_app","version":"1.0"},
                   "download_info":{"url":"file:///fictional/app.whl","archive_info":{"hashes":{"sha256":digest}}}}]}),encoding="utf8")
                outputs=[]
                for prefix,cwd in prefixes:
                    proc=subprocess.run(prefix+["pip-plan-review",str(plan_contract),str(plan),"--require-contract-sha256",plan_pin],
                        cwd=cwd,capture_output=True,timeout=60)
                    self.assertEqual(proc.returncode,status,proc.stderr);outputs.append(proc.stdout)
                self.assertEqual(outputs[0],outputs[1]);self.assertEqual(outputs[0],outputs[2])
                self.assertEqual(json.loads(outputs[0])["matched"],status==0)



            # Check actual wheelhouse bytes with each packaged scanner.
            house=root/"wheelhouse";house.mkdir()
            local=house/dep.name;local.write_bytes(dep_original[dep])
            plan.write_text(json.dumps({"version":"1","install":[{"metadata":{"name":"packreceipt_demo_app","version":"1.0"},
                "download_info":{"url":"file:///fictional/"+dep.name,"archive_info":{"hashes":{"sha256":artifact}}}}]}),encoding="utf8")
            for status in (0,1):
                if status:local.write_bytes(dep_original[dep_bad])
                outputs=[]
                for prefix,cwd in prefixes:
                    proc=subprocess.run(prefix+["pip-plan-review",str(plan_contract),str(plan),"--require-contract-sha256",plan_pin,
                         "--wheelhouse",str(house)],cwd=cwd,capture_output=True,timeout=60)
                    self.assertEqual(proc.returncode,status,proc.stderr);outputs.append(proc.stdout)
                self.assertEqual(outputs[0],outputs[1]);self.assertEqual(outputs[0],outputs[2])
                self.assertTrue(json.loads(outputs[0])["plan_matched"])
                self.assertEqual(json.loads(outputs[0])["wheelhouse"]["matched"],status==0)
            print("pip wheelhouse review: 6 source/zipapp/installed commands, exact agreement")
            requirements=[]
            for j,(prefix,cwd) in enumerate(prefixes):
                output=root/f"lock-{j}.txt"
                proc=subprocess.run(prefix+["pip-lock",str(plan_contract),"--require-contract-sha256",plan_pin,
                     "--out",str(output)],cwd=cwd,capture_output=True,timeout=60)
                self.assertEqual(proc.returncode,0,proc.stderr)
                requirements.append((proc.stdout,output.read_bytes()))
            self.assertEqual(requirements[0],requirements[1]);self.assertEqual(requirements[0],requirements[2])


            # The official GGUF command uses the same read-only parser from
            # source, portable zipapp and actually installed wheel.
            from examples.public_gguf_header_replay import fixture
            from packreceipt.gguf_header_review import inspect_bytes
            gguf=folder/"approved.gguf";gguf.write_bytes(fixture())
            overlap=folder/"overlap.gguf";overlap.write_bytes(fixture(0))
            unaligned=folder/"unaligned.gguf";unaligned.write_bytes(fixture(17))
            report=inspect_bytes(gguf.read_bytes(),gguf.stat().st_size)
            header=folder/"header.gguf";header.write_bytes(gguf.read_bytes()[:report["header_bytes"]])
            pin=report["header_sha256"]
            inventory={p:p.read_bytes() for p in (gguf,overlap,unaligned,header)}
            full_size=str(gguf.stat().st_size)
            for args,status in [
                ([str(gguf)],0),([str(overlap)],2),([str(unaligned)],2),
                ([str(header),"--declared-file-size",full_size,"--require-header-sha256",pin],0),
                ([str(header),"--declared-file-size",full_size,"--require-header-sha256","0"*64],2),
                ([str(header)],2)]:
                results=[]
                for prefix,cwd in prefixes:
                    proc=subprocess.run(prefix+["gguf-header-review"]+args,cwd=cwd,capture_output=True,timeout=60)
                    self.assertEqual(proc.returncode,status,proc.stderr)
                    results.append(proc.stdout)
                self.assertEqual(results[0],results[1]);self.assertEqual(results[0],results[2])
                if status==0:
                    self.assertEqual(json.loads(results[0])["declared_tensor_payload_bytes"],32)
                else:
                    self.assertEqual(results[0],b"")
            self.assertEqual(inventory,{p:p.read_bytes() for p in inventory})
            print("gguf-header-review: 18 source/zipapp/installed commands, exact agreement, zero input modification")

            # The same installed tools must support a semantic GLB comparison,
            # not just package-byte acceptance.
            def make(doc,data):
                j=json.dumps(doc).encode();j+=b" "*((-len(j))%4)
                return (struct.pack("<4sII",b"glTF",2,28+len(j)+len(data))
                        +struct.pack("<II",len(j),0x4e4f534a)+j
                        +struct.pack("<II",len(data),0x004e4942)+data)
            coords=struct.pack("<9f",0,0,0,1,0,0,0,1,0)
            indices=struct.pack("<3H",0,1,2)
            doc={"asset":{"version":"2.0"},"buffers":[{"byteLength":42}],
                 "bufferViews":[{"buffer":0,"byteLength":36},
                                {"buffer":0,"byteOffset":36,"byteLength":6}],
                 "accessors":[{"bufferView":0,"componentType":5126,"count":3,"type":"VEC3","min":[0,0,0],"max":[1,1,0]},
                              {"bufferView":1,"componentType":5123,"count":3,"type":"SCALAR"}],
                 "meshes":[{"primitives":[{"attributes":{"POSITION":0},"indices":1}]}],
                 "nodes":[{"mesh":0}],"scenes":[{"nodes":[0]}],"scene":0}
            reference=folder/"approved.glb";reference.write_bytes(make(doc,coords+indices+b"\0\0"))
            same=folder/"copy.glb";same.write_bytes(reference.read_bytes())
            flipped=folder/"flipped.glb";flipped.write_bytes(make(doc,coords+struct.pack("<3H",0,2,1)+b"\0\0"))
            invalid=folder/"invalid.glb";invalid.write_bytes(b"not GLB")
            inventory={p:p.read_bytes() for p in (reference,same,flipped,invalid)}
            pin=hashlib.sha256(inventory[reference]).hexdigest()
            for target,approval,expected in [(same,None,0),(same,pin,0),(flipped,pin,1),
                                             (invalid,pin,2),(same,"0"*64,2)]:
                outputs=[]
                for prefix,cwd in prefixes:
                    args=["gltf-triangle-review",str(reference),str(target)]
                    if approval:args+=["--require-approved-sha256",approval]
                    proc=subprocess.run(prefix+args,cwd=cwd,timeout=60,capture_output=True)
                    self.assertEqual(proc.returncode,expected,proc.stderr)
                    outputs.append(proc.stdout)
                self.assertEqual(outputs[0],outputs[1]);self.assertEqual(outputs[0],outputs[2])
                if expected==2:self.assertEqual(outputs[0],b"")
                else:
                    result=json.loads(outputs[0])
                    self.assertEqual(result["matched"],expected==0)
                    self.assertEqual(result["approved"]["glb_sha256"],pin)
                    self.assertEqual(result["received"]["glb_sha256"],hashlib.sha256(inventory[target]).hexdigest())
            self.assertEqual(inventory,{p:p.read_bytes() for p in inventory})
            print("gltf-triangle-review: 15 source/zipapp/installed commands, exact agreement, zero input modification")

            # Morph positions use an explicit opt-in. The same base and target
            # bytes may resolve to a different pose, and a baked pose can match.
            import copy
            morph_doc=copy.deepcopy(doc)
            morph_doc["buffers"][0]["byteLength"]=78
            morph_doc["bufferViews"][1]["byteOffset"]=72
            morph_doc["bufferViews"].append({"buffer":0,"byteOffset":36,"byteLength":36})
            morph_doc["accessors"].append({"bufferView":2,"componentType":5126,"count":3,
                "type":"VEC3","min":[0,0,0],"max":[0,0,1]})
            morph_doc["meshes"][0]["weights"]=[1]
            morph_doc["meshes"][0]["primitives"][0]["targets"]=[{"POSITION":2}]
            morph_bins=coords+struct.pack("<9f",0,0,1,0,0,0,0,0,0)+indices+b"\0\0"
            morph=folder/"morph.glb";morph.write_bytes(make(morph_doc,morph_bins))
            changed=copy.deepcopy(morph_doc);changed["nodes"][0]["weights"]=[0]
            wrong_pose=folder/"wrong-pose.glb";wrong_pose.write_bytes(make(changed,morph_bins))
            baked_doc=copy.deepcopy(doc);baked_doc["accessors"][0]["max"]=[1,1,1]
            baked=folder/"baked.glb";baked.write_bytes(make(baked_doc,struct.pack("<9f",0,0,1,1,0,0,0,1,0)+indices+b"\0\0"))
            before={p:p.read_bytes() for p in (morph,wrong_pose,baked)}
            pose_pin=hashlib.sha256(before[morph]).hexdigest()
            for target,pin,flag,status in [(morph,pose_pin,True,0),(wrong_pose,pose_pin,True,1),
                                           (baked,pose_pin,True,0),(morph,pose_pin,False,2),
                                           (morph,"0"*64,True,2),(invalid,pose_pin,True,2)]:
                outputs=[]
                for prefix,cwd in prefixes:
                    args=["gltf-triangle-review",str(morph),str(target),"--require-approved-sha256",pin]
                    if flag:args+=["--default-morph-pose"]
                    proc=subprocess.run(prefix+args,cwd=cwd,timeout=60,capture_output=True)
                    self.assertEqual(proc.returncode,status,proc.stderr)
                    outputs.append(proc.stdout)
                self.assertEqual(outputs[0],outputs[1]);self.assertEqual(outputs[0],outputs[2])
                if status==2:self.assertEqual(outputs[0],b"")
                else:
                    result=json.loads(outputs[0])
                    self.assertEqual(result["scope"],"ordered_triangle_default_morph_pose_f32")
                    self.assertEqual(result["matched"],status==0)
                    self.assertEqual(result["approved"]["glb_sha256"],pose_pin)
                    self.assertEqual(result["received"]["glb_sha256"],hashlib.sha256(before[target]).hexdigest())
                    if target==wrong_pose:self.assertEqual(result["approved"]["bin_sha256"],result["received"]["bin_sha256"])
                    if target==baked:self.assertNotEqual(result["approved"]["bin_sha256"],result["received"]["bin_sha256"])
            self.assertEqual(before,{p:p.read_bytes() for p in before})
            print("default morph pose: 18 source/zipapp/installed commands; baked match, wrong default reject")

            # Source, portable and installed npm export review must agree as well.
            target=b"module.exports = 17;\n"
            alternate=b"module.exports = 71;\n"
            npm_contract=root/"npm-contract.json"
            npm_contract.write_text(json.dumps({"package":"fixture","targets":[
                {"subpath":".","mode":"require","path":"index.cjs",
                 "sha256":hashlib.sha256(target).hexdigest()}]}),encoding="utf8")
            contract_pin=hashlib.sha256(npm_contract.read_bytes()).hexdigest()
            def npm_archive(name,export,payload,include=True):
                path=folder/(name+".tgz")
                data={"package/package.json":json.dumps({"name":"fixture","exports":{"require":export}}).encode(),
                      "package/alternate.cjs":alternate}
                if include:data["package/index.cjs"]=payload
                with tarfile.open(path,"w:gz") as ar:
                    for key,val in data.items():
                        info=tarfile.TarInfo(key);info.size=len(val)
                        ar.addfile(info,io.BytesIO(val))
                return path
            good=npm_archive("good","./index.cjs",target)
            wrong_binding=npm_archive("wrong_binding","./alternate.cjs",target)
            missing=npm_archive("missing","./index.cjs",target,False)
            wrong_bytes=npm_archive("wrong_bytes","./index.cjs",alternate)
            bad=root/"bad.tgz";bad.write_bytes(b"not gzip")
            archives={p:p.read_bytes() for p in (good,wrong_binding,missing,wrong_bytes,bad,npm_contract)}
            for archive,approval,expected in [(good,contract_pin,0),(wrong_binding,contract_pin,1),
                                              (missing,contract_pin,1),(wrong_bytes,contract_pin,1),
                                              (bad,contract_pin,2),(good,"0"*64,2)]:
                outputs=[]
                for prefix,cwd in prefixes:
                    proc=subprocess.run(prefix+["npm-export-review",str(archive),str(npm_contract),
                                                 "--require-contract-sha256",approval],cwd=cwd,
                                        timeout=60,capture_output=True)
                    self.assertEqual(proc.returncode,expected,proc.stderr)
                    outputs.append(proc.stdout)
                self.assertEqual(outputs[0],outputs[1]);self.assertEqual(outputs[0],outputs[2])
                if expected==2:self.assertEqual(outputs[0],b"")
                else:
                    result=json.loads(outputs[0])
                    self.assertEqual(result["matched"],expected==0)
                    self.assertEqual(result["artifact_sha256"],hashlib.sha256(archives[archive]).hexdigest())
                    self.assertEqual(result["contract_sha256"],contract_pin)
                    row=result["targets"][0]
                    if archive==wrong_binding:self.assertFalse(row["path_matches"])
                    if archive==missing:self.assertFalse(row["present"])
                    if archive==wrong_bytes:self.assertTrue(row["path_matches"]);self.assertFalse(row["sha256_matches"])
            self.assertEqual(archives,{p:p.read_bytes() for p in archives})
            print("npm-export-review: 18 source/zipapp/installed commands, exact agreement, zero input modification")

            # The actual cmd-shim 8.0.0 generated fixture is data only.
            # No batch file is invoked by any of the three receipt forms.
            app=root/"bin-application";app.mkdir()
            p=app/"node_modules/a-direct";p.mkdir(parents=True)
            b=app/"node_modules/.bin";b.mkdir()
            (app/"package.json").write_text('{"dependencies":{"a-direct":"1"}}',encoding="utf8")
            (p/"package.json").write_text('{"bin":{"check-bin":"cli.js"}}',encoding="utf8")
            payload=b'#!/usr/bin/env node\nconsole.log("DIRECT")\n'
            (p/"cli.js").write_bytes(payload)
            cmd_contract=root/"bin-contract.json"
            raw=json.dumps(dict(package="a-direct",bin="check-bin",path="cli.js",
                                sha256=hashlib.sha256(payload).hexdigest())).encode()
            cmd_contract.write_bytes(raw);bin_pin=hashlib.sha256(raw).hexdigest()
            original=base64.b64decode((ROOT/"examples/npm-cmd-shim-fixture.b64").read_bytes().strip(),validate=True)
            shim=b/"check-bin.cmd"
            for content,pin,expected in (
                    (original,bin_pin,0),
                    (original.replace(b"a-direct",b"b-old"),bin_pin,1),
                    (original+b"REM additional line\r\n",bin_pin,2),
                    (original,"0"*64,2)):
                shim.write_bytes(content);outputs=[]
                for prefix,cwd in prefixes:
                    proc=subprocess.run(prefix+["npm-bin-review",str(app),str(cmd_contract),
                        "--require-contract-sha256",pin,"--windows-cmd-shim"],
                        cwd=cwd,timeout=60,capture_output=True)
                    self.assertEqual(proc.returncode,expected,proc.stderr)
                    outputs.append(proc.stdout)
                self.assertEqual(outputs[0],outputs[1]);self.assertEqual(outputs[0],outputs[2])
                if expected==2:self.assertEqual(outputs[0],b"")
                else:self.assertEqual(json.loads(outputs[0])["matched"],expected==0)
                self.assertEqual(shim.read_bytes(),content)
                self.assertEqual(cmd_contract.read_bytes(),raw)
                self.assertEqual((p/"cli.js").read_bytes(),payload)
            print("npm-bin-review CMD: 12 source/zipapp/installed commands, exact agreement, no execution")

            # Opt-in browser mode must also be identical in the packaged CLI.
            browser_contract=root/"browser-contract.json"
            browser_contract.write_text(json.dumps({"package":"fixture","targets":[
                {"subpath":".","mode":"browser-import","path":"client.mjs",
                 "sha256":hashlib.sha256(target).hexdigest()},
                {"subpath":".","mode":"import","path":"server.mjs",
                 "sha256":hashlib.sha256(alternate).hexdigest()}]}),encoding="utf8")
            browser_pin=hashlib.sha256(browser_contract.read_bytes()).hexdigest()
            for case,conditions,client,expected in [
                ("browser-correct",{"browser":"./client.mjs","default":"./server.mjs"},target,0),
                ("browser-shadowed",{"default":"./server.mjs","browser":"./client.mjs"},target,1),
                ("browser-absent",{"browser":"./client.mjs","default":"./server.mjs"},None,1),
                ("browser-wrong-bytes",{"browser":"./client.mjs","default":"./server.mjs"},alternate,1),
            ]:
                archive=folder/(case+".tgz")
                members={"package/package.json":json.dumps({"name":"fixture","exports":conditions}).encode(),
                         "package/server.mjs":alternate}
                if client is not None:members["package/client.mjs"]=client
                with tarfile.open(archive,"w:gz") as ar:
                    for key,val in members.items():
                        info=tarfile.TarInfo(key);info.size=len(val);ar.addfile(info,io.BytesIO(val))
                before=archive.read_bytes()
                outputs=[]
                for prefix,cwd in prefixes:
                    proc=subprocess.run(prefix+["npm-export-review",str(archive),str(browser_contract),
                                                 "--require-contract-sha256",browser_pin],cwd=cwd,
                                        timeout=60,capture_output=True)
                    self.assertEqual(proc.returncode,expected,proc.stderr)
                    outputs.append(proc.stdout)
                self.assertEqual(outputs[0],outputs[1]);self.assertEqual(outputs[0],outputs[2])
                self.assertEqual(json.loads(outputs[0])["matched"],expected==0)
                self.assertTrue(json.loads(outputs[0])["targets"][1]["matched"])
                self.assertEqual(archive.read_bytes(),before)
            print("npm browser export: 12 source/zipapp/installed commands, exact agreement")

            # SQLite metadata and reference acceptance uses the exact same command
            # on source, portable and installed builds.
            import sqlite3
            from contextlib import closing
            if sqlite3.sqlite_version_info >= (3,37,0):
                approved_fk=root/"approved-fk.json"
                approved_fk.write_text(json.dumps({"tables":{"parent":[],"child":[
                    {"parent":"parent","columns":[["parent_id","id"]],
                     "on_update":"NO ACTION","on_delete":"CASCADE"}]}}),encoding="utf8")
                fk_pin=hashlib.sha256(approved_fk.read_bytes()).hexdigest()
                db_cases=[]
                for name,declared,child,status in [
                    ("match"," REFERENCES parent(id) ON DELETE CASCADE",17,0),
                    ("orphan"," REFERENCES parent(id) ON DELETE CASCADE",71,1),
                    ("dropped","",71,1),
                    ("changed"," REFERENCES parent(id) ON DELETE RESTRICT",17,1)]:
                    p=folder/(name+".db")
                    with closing(sqlite3.connect(p)) as db:
                        db.execute("PRAGMA foreign_keys=OFF")
                        db.executescript("CREATE TABLE parent(id INTEGER PRIMARY KEY);"
                                         "CREATE TABLE child(parent_id INTEGER"+declared+");"
                                         "INSERT INTO parent VALUES(17);")
                        db.execute("INSERT INTO child VALUES(?)",(child,))
                        db.commit()
                    db_cases.append((p,fk_pin,status))
                bad_db=folder/"bad.db";bad_db.write_bytes(b"not sqlite")
                db_cases.extend([(bad_db,fk_pin,2),(db_cases[0][0],"0"*64,2)])
                before={p:p.read_bytes() for p,_,_ in db_cases}
                for p,pin,status in db_cases:
                    outputs=[]
                    for prefix,cwd in prefixes:
                        proc=subprocess.run(prefix+["sqlite-fk-review",str(p),str(approved_fk),
                                                     "--require-contract-sha256",pin],
                                            cwd=cwd,timeout=60,capture_output=True)
                        self.assertEqual(proc.returncode,status,proc.stderr)
                        outputs.append(proc.stdout)
                    self.assertEqual(outputs[0],outputs[1]);self.assertEqual(outputs[0],outputs[2])
                    if status==2:self.assertEqual(outputs[0],b"")
                    else:
                        result=json.loads(outputs[0])
                        self.assertEqual(result["matched"],status==0)
                        self.assertTrue(result["integrity_ok"])
                        self.assertEqual(result["artifact_sha256"],hashlib.sha256(before[p]).hexdigest())
                        self.assertEqual(result["contract_sha256"],fk_pin)
                        self.assertEqual(result["foreign_key_violations"],int(p.stem=="orphan"))
                        self.assertEqual(result["declared_relations_match"],p.stem not in {"dropped","changed"})
                self.assertEqual(before,{p:p.read_bytes() for p in before})
                self.assertTrue(all(not Path(str(p)+suffix).exists()
                                    for p in before for suffix in ("-wal","-shm","-journal")))
                print("sqlite-fk-review: 18 source/zipapp/installed commands, exact agreement, zero input modification")
