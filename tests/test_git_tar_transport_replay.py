"""Actual Git archive and gzip replay on trusted, generated fixtures only."""
import gzip
import hashlib
import io
from pathlib import Path
import shutil
import subprocess
import tarfile
from tempfile import TemporaryDirectory
import unittest

from examples.git_tree_zip_review import tree_manifest


@unittest.skipUnless(shutil.which('git'), 'requires Git')
class GitTarTransportReplay(unittest.TestCase):
    def test_gzip_transport_identity_is_not_member_identity(self):
        with TemporaryDirectory() as td:
            repo = Path(td)
            def git(*args):
                return subprocess.check_output(['git', '-C', str(repo), *args],
                                               stderr=subprocess.PIPE)
            git('init', '-q')
            git('config', 'core.autocrlf', 'false')
            (repo / 'notes.txt').write_bytes(b'approved\n' * 100)
            (repo / '图.txt').write_bytes(b'content\n')
            git('add', '--', 'notes.txt', '图.txt')
            git('-c', 'user.name=Fixture', '-c', 'user.email=fixture@example.invalid',
                'commit', '-qm', 'fixture')
            commit = git('rev-parse', 'HEAD').decode('ascii').strip()
            approved = tree_manifest(repo, commit)['files']
            raw = git('archive', '--format=tar', commit)
            # Three valid gzip wrappers around exactly the same tar bytes.
            wrappers = [gzip.compress(raw, compresslevel=level, mtime=stamp)
                        for level, stamp in ((1, 0), (9, 0), (9, 100))]
            self.assertEqual(len({hashlib.sha256(w).digest() for w in wrappers}), 3)
            self.assertEqual(len(wrappers[1]), len(wrappers[2]))
            for wrapped in wrappers:
                decoded = gzip.decompress(wrapped)
                self.assertEqual(decoded, raw)
                # Read file bytes in memory; no extraction to the filesystem.
                with tarfile.open(fileobj=io.BytesIO(decoded), mode='r:') as archive:
                    rows = [{"path": m.name, "size": m.size,
                             "sha256": hashlib.sha256(archive.extractfile(m).read()).hexdigest()}
                            for m in archive if m.isfile()]
                self.assertEqual(sorted(rows, key=lambda r: r['path']), approved)
            self.assertEqual(git('status', '--porcelain'), b'')
