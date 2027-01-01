import hashlib,subprocess,sys,tempfile,unittest
from pathlib import Path
from zipfile import ZipFile
from wheel_prepared_metadata_receipt import review

BASE=b'Metadata-Version: 2.4\nName: forecast\nVersion: 1.0\n'
PREP=BASE+b'Requires-External: Graphviz\nRequires-External: Graphviz\n\n'
class Tests(unittest.TestCase):
    def test_multiplicity_identity_and_cli(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d,'METADATA');p.write_bytes(PREP);w=Path(d,'result.whl')
            def write(data):
                with ZipFile(w,'w') as z:z.writestr('forecast-1.0.dist-info/METADATA',data)
            command=[sys.executable,'-B',str(Path(__file__).with_name('wheel_prepared_metadata_receipt.py')),str(p),str(w),'--require-prepared-sha256',hashlib.sha256(PREP).hexdigest()]
            for data,code in [(PREP,0),(BASE+b'Requires-External: Graphviz\n\n',1),(PREP.replace(b'forecast',b'other'),1),(PREP.replace(b'Graphviz',b'Ghostscript'),1)]:
                write(data);self.assertEqual(subprocess.run(command,capture_output=True).returncode,code)
            write(PREP);self.assertTrue(review(PREP,w)['matched'])
            self.assertEqual(subprocess.run(command[:-1]+['0'*64],capture_output=True).returncode,2)
            with ZipFile(w,'a') as z:z.writestr('other-1.0.dist-info/METADATA',PREP)
            self.assertEqual(subprocess.run(command,capture_output=True).returncode,2)
if __name__=='__main__':unittest.main()
