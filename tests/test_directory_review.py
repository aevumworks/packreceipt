from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import zipfile

from examples.directory_review import review
from packreceipt.core import ReceiptError, scan, compare

ROOT=Path(__file__).resolve().parents[1]


class DirectoryReviewTests(unittest.TestCase):
    def test_actual_zip_and_output_precondition(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); approved=root/'approved'; approved.mkdir()
            (approved/'assets').mkdir();(approved/'receipts').mkdir()
            (approved/'assets'/'note.txt').write_text('fictional',encoding='utf-8')
            manifest=scan(approved)
            for mode in ('files','withdirs'):
                archive_path=root/f'{mode}.zip'; receiver=root/mode
                with zipfile.ZipFile(archive_path,'w') as archive:
                    for p in sorted(approved.rglob('*')):
                        if mode=='withdirs' or p.is_file(): archive.write(p,p.relative_to(approved))
                with zipfile.ZipFile(archive_path) as archive: archive.extractall(receiver)
                self.assertEqual(compare(manifest,scan(receiver))['counts']['unchanged'],1)
                self.assertEqual(review(receiver,['receipts'])['review_count'],int(mode=='files'))
                proc=subprocess.run([sys.executable,'-m','packreceipt','scan',str(receiver/'assets'),'--out',str(receiver/'receipts'/'manifest.json')],cwd=ROOT,capture_output=True,text=True)
                self.assertEqual(proc.returncode,2 if mode=='files' else 0,proc.stderr)

    def test_file_missing_and_input_scope(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);(root/'file').write_text('x',encoding='utf-8')
            statuses=review(root,['file','not-yet','file/sub'])['directories']
            self.assertEqual([r['status'] for r in statuses],['not_directory','missing','not_directory'])
            for paths in ([],['../escape'],['a','a']):
                with self.assertRaises(ReceiptError): review(root,paths)
            self.assertEqual((root/'file').read_text(encoding='utf-8'),'x')
