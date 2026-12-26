import gzip
import io
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from examples.tar_manifest_review import compare
from examples.git_tree_zip_review import tree_manifest
from packreceipt.core import ReceiptError, scan

ROOT=Path(__file__).resolve().parents[1]


class TarManifestReviewTests(unittest.TestCase):
    def test_trusted_small_handoff_and_actual_cli(self):
        with TemporaryDirectory() as td:
            root=Path(td); approved=root/'approved';approved.mkdir()
            (approved/'图.txt').write_bytes(b'approved');(approved/'notes.txt').write_bytes(b'notes')
            manifest=scan(approved)
            ref=root/'receipt.json';ref.write_text(json.dumps(manifest),encoding='utf-8')
            def make(name,rows):
                path=root/(name+'.tar.gz')
                with tarfile.open(path,'w:gz') as archive:
                    for rel,data in rows:
                        member=tarfile.TarInfo('delivery/'+rel);member.size=len(data)
                        archive.addfile(member,io.BytesIO(data))
                return path
            original=[('图.txt',b'approved'),('notes.txt',b'notes')]
            for name,rows,expected in (
                ('complete',original,[]),
                ('missing',original[:1],[{'path':'notes.txt','status':'missing'}]),
                ('same_size',[('图.txt',b'rejected'),original[1]],[{'path':'图.txt','status':'digest_mismatch'}]),
                ('size',[('图.txt',b'short'),original[1]],[{'path':'图.txt','status':'size_mismatch'}]),
                ('extra',original+[('extra.txt',b'extra')],[{'path':'extra.txt','status':'unexpected'}]),
            ):
                with self.subTest(name=name):
                    path=make(name,rows);before=path.read_bytes()
                    self.assertEqual(compare(manifest,path,strip_prefix='delivery')['issues'],expected)
                    proc=subprocess.run([sys.executable,'-m','examples.tar_manifest_review',str(ref),str(path),'--strip-prefix','delivery'],cwd=ROOT,capture_output=True,text=True)
                    self.assertEqual(proc.returncode,int(bool(expected)),proc.stderr)
                    self.assertEqual(path.read_bytes(),before)
            duplicate=make('duplicate',original+[original[0]])
            with self.assertRaisesRegex(ReceiptError,'duplicate'):
                compare(manifest,duplicate,strip_prefix='delivery')
            with self.assertRaises(ReceiptError): compare(manifest,path,strip_prefix='unrelated')
            corrupted=root/'truncated.tar.gz';corrupted.write_bytes(path.read_bytes()[:-8])
            with self.assertRaises(EOFError): compare(manifest,corrupted,strip_prefix='delivery')

    def test_explicit_zero_trailer_contract(self):
        with TemporaryDirectory() as td:
            root=Path(td);approved=root/'approved';approved.mkdir()
            (approved/'notes.txt').write_bytes(b'notes')
            manifest=scan(approved)
            def raw_archive(name,data):
                buf=io.BytesIO()
                with tarfile.open(fileobj=buf,mode='w') as archive:
                    member=tarfile.TarInfo(name);member.size=len(data)
                    archive.addfile(member,io.BytesIO(data))
                return buf.getvalue()
            first=raw_archive('notes.txt',b'notes')
            second=raw_archive('extra.txt',b'extra')
            for name,raw,ok in (
                ('padded',first,True),
                ('exact_end',first[:2048],True),
                ('no_end',first[:1024],False),
                ('one_zero',first[:1536],False),
                ('concatenated',first+second,False),
                ('nonzero_tail',first+b'notes',False),
                ('nonblock_tail',first+b'\0',False),
            ):
                with self.subTest(name=name):
                    path=root/(name+'.tar.gz')
                    path.write_bytes(gzip.compress(raw))
                    self.assertTrue(compare(manifest,path)['matched'])
                    if ok:
                        self.assertTrue(compare(manifest,path,require_zero_trailer=True)['matched'])
                    else:
                        with self.assertRaisesRegex(ReceiptError,'zero TAR end'):
                            compare(manifest,path,require_zero_trailer=True)
            ref=root/'approved.json';ref.write_text(json.dumps(manifest),encoding='utf-8')
            path=root/'concatenated.tar.gz'
            result=subprocess.run([sys.executable,'-m','examples.tar_manifest_review',
                                   str(ref),str(path),'--require-zero-trailer'],
                                  cwd=ROOT,capture_output=True,text=True)
            self.assertEqual(result.returncode,2,result.stderr)
            self.assertIn('zero TAR end',result.stderr)

    def test_ordinary_scope_and_decompression_budget(self):
        with TemporaryDirectory() as td:
            root=Path(td);approved=root/'approved';approved.mkdir()
            (approved/'notes.txt').write_bytes(b'notes')
            path=root/'types.tar.gz'
            with tarfile.open(path,'w:gz') as archive:
                member=tarfile.TarInfo('notes.txt');member.size=5
                archive.addfile(member,io.BytesIO(b'notes'))
                link=tarfile.TarInfo('reference.txt');link.type=tarfile.SYMTYPE;link.linkname='notes.txt'
                archive.addfile(link)
            with self.assertRaisesRegex(ReceiptError,'unsupported'):
                compare(scan(approved),path)
            with patch('examples.tar_manifest_review.MAX_RAW',1024):
                self.assertLess(path.stat().st_size,1024)
                with self.assertRaisesRegex(ReceiptError,'decompressed'):
                    compare(scan(approved),path)

    @unittest.skipUnless(shutil.which('git'),'requires Git')
    def test_actual_git_archive_and_repacked_transport(self):
        with TemporaryDirectory() as td:
            root=Path(td);repo=root/'repo';repo.mkdir()
            def git(*args):return subprocess.check_output(['git','-C',str(repo),*args],stderr=subprocess.PIPE)
            git('init','-q');git('config','core.autocrlf','false')
            (repo/'readme.txt').write_bytes(b'notes\n');(repo/'图.txt').write_bytes(b'content\n')
            git('add','--','readme.txt','图.txt')
            git('-c','user.name=Fixture','-c','user.email=fixture@example.invalid','commit','-qm','fixture')
            commit=git('rev-parse','HEAD').decode().strip(); manifest=tree_manifest(repo,commit)
            raw=git('archive','--format=tar','--prefix=source/',commit)
            for i,(level,stamp) in enumerate(((1,0),(9,0),(9,100))):
                p=root/f'archive-{i}.tar.gz';p.write_bytes(gzip.compress(raw,compresslevel=level,mtime=stamp))
                result=compare(manifest,p,strip_prefix='source',require_zero_trailer=True)
                self.assertTrue(result['matched']);self.assertEqual(result['members_hashed'],2)
