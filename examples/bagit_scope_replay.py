"""Compare legitimate BagIt package validation and an exact folder snapshot."""
import importlib.metadata
import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory

from packreceipt.core import compare, scan


def replay():
    import bagit
    with TemporaryDirectory(prefix='bagit-scope-') as directory:
        root=Path(directory);source=root/'source';source.mkdir()
        (source/'fixture.txt').write_text('fictional data',encoding='utf-8')
        bagit.make_bag(str(source),checksums=['sha256'])
        baseline=scan(source)
        results={}
        for name in ('control','review_note','extra_payload','changed_tag'):
            candidate=root/name;shutil.copytree(source,candidate)
            if name=='review_note':
                (candidate/'review-note.txt').write_text('reviewed',encoding='utf-8')
            elif name=='extra_payload':
                (candidate/'data'/'extra.txt').write_text('extra',encoding='utf-8')
            elif name=='changed_tag':
                tag=candidate/'bag-info.txt';tag.write_text(tag.read_text(encoding='utf-8')+'External-Identifier: fictional\n',encoding='utf-8')
            try:
                bagit.Bag(str(candidate)).validate();valid=True
            except bagit.BagValidationError:
                valid=False
            counts=compare(baseline,scan(candidate))['counts']
            results[name]={'bagit_valid':valid,'snapshot_matches':not any(counts[k] for k in ('modified','moved','added','removed')),
                           'counts':counts}
        expected={'control':(True,True),'review_note':(True,False),'extra_payload':(False,False),'changed_tag':(False,False)}
        for label,(bag,match) in expected.items():
            if (results[label]['bagit_valid'],results[label]['snapshot_matches'])!=(bag,match):
                raise RuntimeError('unexpected package scope result')
        return {'bagit_version':importlib.metadata.version('bagit'),'cases':results}


if __name__=='__main__':
    print(json.dumps(replay(),indent=2))
