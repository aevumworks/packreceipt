"""Check explicitly required directory paths on a stable, trusted local folder."""
import argparse
import json
from pathlib import Path
import stat

from packreceipt.core import ReceiptError, is_link, validate_path


def review(root, expected):
    if not isinstance(expected,list) or not 1 <= len(expected) <= 500:
        raise ReceiptError('Expected 1–500 relative directory paths')
    paths=[validate_path(p) for p in expected]
    if len(set(paths))!=len(paths):
        raise ReceiptError('Expected unique directory paths')
    root=root.absolute()
    for parent in (*root.parents,root):
        info=parent.lstat()
        if is_link(info) or not stat.S_ISDIR(info.st_mode):
            raise ReceiptError('Expected regular root and ancestors')
    rows=[]
    for relative in paths:
        current=root;status='present'
        for part in relative.split('/'):
            current=current/part
            try:
                info=current.lstat()
            except FileNotFoundError:
                status='missing';break
            if is_link(info):
                raise ReceiptError('Linked path unsupported')
            if not stat.S_ISDIR(info.st_mode):
                status='not_directory';break
        rows.append({'path':relative,'status':status})
    return {'kind':'required_directory_review','directories':rows,
            'review_count':sum(r['status']!='present' for r in rows)}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('root',type=Path);p.add_argument('expected',type=Path,help='JSON array of required relative directories')
    a=p.parse_args()
    try:
        if a.expected.stat().st_size>1024*1024:
            raise ReceiptError('Directory list exceeds 1 MiB')
        result=review(a.root,json.loads(a.expected.read_text(encoding='utf-8')))
        print(json.dumps(result,ensure_ascii=True))
    except (OSError,ValueError,TypeError) as exc:
        p.error(str(exc))
    return int(bool(result['review_count']))


if __name__=='__main__':
    raise SystemExit(main())
