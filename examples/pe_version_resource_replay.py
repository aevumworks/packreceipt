"""Inspect fixed, official binary packages without executing their members."""
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
import zipfile

from examples.pe_version_review import review

ARTIFACTS={
 "uv-0.13.15-py3-none-win_amd64.whl":"6183584b554ee33119f58fde4fb7b30bbabc31515a8b4f6bcc7933dc9810c97b",
 "uv-0.14.0-py3-none-win_amd64.whl":"bf2aa77b0798ddc74520593c4a89f37deca603761eec08a792587a934f42ecb3",
 "python-3.12.10-embed-amd64.zip":"4acbed6dd1c744b0376e3b1cf57ce906f9dc9e95e68824584c8099a63025a3c3",
}

def main(folder):
    rows=[]
    with TemporaryDirectory() as tmp:
        for artifact,pin in ARTIFACTS.items():
            source=Path(folder)/artifact
            assert hashlib.sha256(source.read_bytes()).hexdigest()==pin
            names=("uv.exe","uvw.exe","uvx.exe") if artifact.startswith("uv-") else ("python.exe","pythonw.exe")
            with zipfile.ZipFile(source) as z:
                for name in names:
                    entries=[i for i in z.infolist() if Path(i.filename).name==name]
                    assert len(entries)==1 and entries[0].file_size<=64*1024*1024
                    data=z.read(entries[0]);binary=Path(tmp)/name;binary.write_bytes(data)
                    sha=hashlib.sha256(data).hexdigest()
                    receipt=review(binary,sha)
                    output=subprocess.check_output(["objdump","-p",str(binary)],text=True)
                    section=output.split("The .rsrc Resource Directory section:",1)[1]
                    ids=[int(x,16) for x in re.findall(r"^\s*[0-9a-fA-F]+\s{3}Entry: ID: 0x([0-9a-fA-F]+),",section,re.M)]
                    assert receipt["version_resource_present"]==(16 in ids)
                    assert receipt["status"]==("match" if name.startswith("python") else "different")
                    if name.startswith("python"):
                        assert review(binary,sha,"Python","3.12.10")["status"]=="match"
                        assert review(binary,sha,"Python","3.12.11")["status"]=="different"
                        assert review(binary,sha,expected_fixed_file_version="3.12.10150.1013")["status"]=="match"
                        assert review(binary,sha,expected_fixed_file_version="3.12.10.0")["status"]=="different"
                        assert review(binary,sha,expected_fixed_file_version="3.12.10")["status"]=="unavailable"
                    assert review(binary,"0"*64)["status"]=="unavailable"
                    assert binary.read_bytes()==data
                    rows.append({"artifact":artifact,"member":entries[0].filename,"binary_sha256":sha,
                                 "objdump_version_type_present":16 in ids,**receipt})
            assert hashlib.sha256(source.read_bytes()).hexdigest()==pin
    print(json.dumps({"artifacts":3,"executables":len(rows),"executed_binaries":0,"rows":rows},sort_keys=True))

if __name__=="__main__":main(sys.argv[1])
