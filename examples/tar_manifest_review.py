"""Compare ordinary members of a small trusted tar.gz with an approved manifest."""
import argparse
import gzip
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import tarfile
from zlib import error as CompressionError

from packreceipt.core import ReceiptError, file_stamp, load_manifest, validate_manifest, validate_path

MAX_RAW = 64 * 1024 * 1024
MAX_FILES = 10000
MAX_MEMBER = 32 * 1024 * 1024


def compare(manifest, path, *, strip_prefix=None, require_zero_trailer=False, required_executables=None):
    validate_manifest(manifest)
    expected = {row['path']:row for row in manifest['files']}
    executables = set(required_executables or ())
    if not executables <= expected.keys():
        raise ReceiptError('required executable is absent from approved manifest')
    if (len(expected)>MAX_FILES or sum(r['size'] for r in expected.values())>MAX_RAW
            or any(r['size']>MAX_MEMBER for r in expected.values())
            or not path.is_file() or path.stat().st_size>MAX_RAW):
        raise ReceiptError('manifest or compressed archive exceeds review budget')
    if strip_prefix is not None:
        validate_path(strip_prefix)
        if '/' in strip_prefix:
            raise ReceiptError('expected one exact root component')
    before = file_stamp(path.stat())
    # Small trusted source archives only; bound decompressed data before
    # asking the standard tar parser to enumerate ordinary file members.
    with gzip.open(path,'rb') as stream:
        raw=stream.read(MAX_RAW+1)
    if len(raw)>MAX_RAW:
        raise ReceiptError('decompressed archive exceeds review budget')
    issues,seen,actual,dirs=[],set(),{},set()
    checked=0; prefix_seen=False
    with tarfile.open(fileobj=io.BytesIO(raw),mode='r:') as archive:
        for member in archive:
            if len(seen)>=MAX_FILES:
                raise ReceiptError('member count exceeds review budget')
            directory=member.isdir()
            if (member.type not in (tarfile.REGTYPE,tarfile.AREGTYPE,tarfile.DIRTYPE)
                    or member.sparse is not None or (directory and member.size!=0)
                    or not 0<=member.size<=MAX_MEMBER):
                raise ReceiptError('unsupported ordinary tar member type or size')
            name=validate_path(member.name)
            if name in seen:
                raise ReceiptError('duplicate tar member identity')
            seen.add(name)
            if strip_prefix is not None:
                if name==strip_prefix and directory:
                    prefix_seen=True; continue
                if not name.startswith(strip_prefix+'/'):
                    raise ReceiptError('member outside declared root')
                prefix_seen=True
                name=validate_path(name[len(strip_prefix)+1:])
            if directory:
                dirs.add(name)
            else:
                actual[name]=member
        if require_zero_trailer:
            # The parser's next-header offset excludes the end-of-archive
            # record. Require two zero blocks and only whole zero blocks
            # beyond it; do not treat concatenated archives as one package.
            end = archive.offset
            tail = memoryview(raw)[end:]
            if (end < 0 or end % tarfile.BLOCKSIZE
                    or len(tail) < 2 * tarfile.BLOCKSIZE
                    or len(tail) % tarfile.BLOCKSIZE or any(tail)):
                raise ReceiptError('expected two zero TAR end blocks and only zero block padding')
        if strip_prefix is not None and not prefix_seen:
            raise ReceiptError('declared root is absent')
        for name in actual.keys()|dirs:
            if any(str(parent) in actual for parent in PurePosixPath(name).parents if str(parent)!='.'):
                raise ReceiptError('file/directory identity conflict')
        for name in sorted(expected.keys()|actual.keys()):
            if name not in actual:
                issues.append({'path':name,'status':'missing'}); continue
            if name not in expected:
                issues.append({'path':name,'status':'unexpected'}); continue
            member,row=actual[name],expected[name]
            if name in executables and not member.mode & 0o100:
                issues.append({'path':name,'status':'executable_metadata_missing'})
            if member.size!=row['size']:
                issues.append({'path':name,'status':'size_mismatch'}); continue
            digest=hashlib.sha256(); length=0
            with archive.extractfile(member) as data:
                while block:=data.read(1024*1024):
                    length+=len(block);digest.update(block)
            if length!=row['size'] or digest.hexdigest()!=row['sha256']:
                issues.append({'path':name,'status':'digest_mismatch'})
            checked+=1
    if file_stamp(path.stat())!=before:
        raise ReceiptError('archive changed during review')
    result = {'matched':not issues,'expected_files':len(expected),'archive_files':len(actual),
            'members_hashed':checked,'issues':issues,'stripped_root_prefix':strip_prefix,
            'required_zero_trailer':require_zero_trailer}
    if required_executables is not None:
        result['required_executables'] = len(executables)
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('manifest',type=Path);p.add_argument('archive',type=Path)
    p.add_argument('--strip-prefix',help='explicit single root directory component')
    p.add_argument('--require-zero-trailer',action='store_true',help='require a single TAR end record and only whole zero padding blocks')
    p.add_argument('--require-executable', action='append', help='approved relative path requiring owner execute bit; repeat as needed')
    args=p.parse_args()
    try:
        if args.manifest.stat().st_size>8*1024*1024:
            raise ReceiptError('manifest exceeds review budget')
        result=compare(load_manifest(args.manifest),args.archive,strip_prefix=args.strip_prefix,require_zero_trailer=args.require_zero_trailer,required_executables=args.require_executable)
    except (OSError, ValueError, TypeError, KeyError, RuntimeError, EOFError, tarfile.TarError, CompressionError) as exc:
        p.exit(2,f'Unable to review tar.gz: {exc}\n')
    print(json.dumps(result));return int(not result['matched'])


if __name__=='__main__':
    raise SystemExit(main())
