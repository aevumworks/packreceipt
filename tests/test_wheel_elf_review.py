import json
from pathlib import Path
import struct
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from examples.wheel_tag_replay import write_variant
from packreceipt.wheel_review import inspect,ReviewUnavailable

def header(machine):
    raw=bytearray(64);raw[:7]=b"\x7fELF\x02\x01\x01";struct.pack_into("<H",raw,18,machine)
    struct.pack_into("<I",raw,20,1);struct.pack_into("<H",raw,52,64)
    return bytes(raw)
class ElfWheelTest(unittest.TestCase):
    def test_explicit_machine_and_independent_tags(self):
        with TemporaryDirectory() as tmp:
            p=Path(tmp)/"fixture-1.0-cp312-cp312-manylinux_2_17_x86_64.whl"
            root="fixture-1.0.dist-info/";record=root+"RECORD"
            common={root+"WHEEL":b"Wheel-Version: 1.0\nRoot-Is-Purelib: false\nTag: cp312-cp312-manylinux_2_17_x86_64\n",record:b""}
            for data,code in ((header(62),0),(header(183),1),(b"not ELF",1),(b"\x7fELF",2)):
                write_variant(p,{**common,"fixture/lib.so":data},record)
                before=p.read_bytes()
                self.assertTrue(inspect(p)["matched"])
                a=subprocess.run([sys.executable,"-S","-B","-m","packreceipt","wheel-review",str(p),"--require-elf64-machine","x86_64"],capture_output=True,timeout=15)
                self.assertEqual(a.returncode,code,a.stderr)
                if code!=2:self.assertEqual(json.loads(a.stdout)["matched"],code==0)
                self.assertEqual(p.read_bytes(),before)
            write_variant(p,{**common,"fixture/lib.so":header(62),"fixture/helper":header(183)},record)
            r=inspect(p,require_elf64_machine="x86_64")
            self.assertFalse(r["matched"]);self.assertEqual(len(r["checks"]["elf64_machine"]["elf_members"]),2)
            write_variant(p,common,record)
            self.assertFalse(inspect(p,require_elf64_machine="x86_64")["matched"])
            write_variant(p,{**common,"fixture/lib.so":header(183)},record)
            self.assertFalse(inspect(p,require_elf64_machine="aarch64")["matched"])
