"""Synthetic EPUB chapter delivery experiment; never accepts user files."""
import copy
import hashlib
import json
import re
import subprocess
import tempfile
import zipfile
from pathlib import Path, PurePosixPath
from xml.etree import ElementTree as ET
from examples.epub_spine_review import compare, OPF, CONTAINER, relative
SOURCE = "# North\n\nNORTH_TOKEN\n\n# South\n\nSOUTH_TOKEN\n"
EXPECTED = ["NORTH_TOKEN", "SOUTH_TOKEN"]

def run(*args):
    return subprocess.run(args, check=True, capture_output=True, text=True).stdout

def hashes(z):
    return {p: hashlib.sha256(z.read(p)).hexdigest() for p in z.namelist()}

def replay():
    with tempfile.TemporaryDirectory(prefix="epub-spine-") as root:
        base = Path(root)
        src = base / 'source.md'
        src.write_text(SOURCE, encoding='utf-8')
        original = base / 'original.epub'
        run('pandoc','-f','markdown','-t','epub3','--split-level=1','--metadata','title=Chapter delivery', '-o',str(original),str(src))
        retained = hashlib.sha256(original.read_bytes()).hexdigest()
        result = {}
        with zipfile.ZipFile(original) as z:
            container=ET.fromstring(z.read('META-INF/container.xml'))
            opf_path=container.find(f"{CONTAINER}rootfiles/{CONTAINER}rootfile").get("full-path")
            original_xml=z.read(opf_path)
            original_hashes=hashes(z)
            for case in ['correct','swapped','omitted','duplicate','renamed_ids','nonlinear']:
                doc=ET.fromstring(original_xml)
                manifest=doc.find(OPF+'manifest')
                spine=doc.find(OPF+'spine')
                ids={item.attrib['href']: item.attrib['id'] for item in manifest}
                chapter_ids={}
                for href,id_ in ids.items():
                    if not href.endswith(".xhtml"):
                        continue
                    path=str(PurePosixPath(opf_path).parent / relative(href))
                    content=z.read(path)
                    for marker in EXPECTED:
                        if marker.encode() in content:
                            assert marker not in chapter_ids
                            chapter_ids[marker]=id_
                north=chapter_ids[EXPECTED[0]]; south=chapter_ids[EXPECTED[1]]
                a=next(x for x in spine if x.attrib['idref']==north)
                b=next(x for x in spine if x.attrib['idref']==south)
                if case=='swapped':
                    pos=list(spine).index(a)
                    spine.remove(b); spine.insert(pos,b)
                elif case=='omitted': spine.remove(a)
                elif case=='duplicate': b.set('idref',north)
                elif case=='renamed_ids':
                    for item in manifest:
                        if item.attrib.get('id') in (north,south):
                            item.set('id','renamed_'+item.attrib['id'])
                    a.set('idref','renamed_'+north); b.set('idref','renamed_'+south)
                elif case=='nonlinear': a.set('linear','no')
                candidate=base/(case+'.epub')
                with zipfile.ZipFile(candidate,'w') as dst:
                    for info in z.infolist():
                        payload=z.read(info)
                        if info.filename==opf_path and case!='correct':
                            payload=ET.tostring(doc,encoding='utf-8',xml_declaration=True)
                        dst.writestr(copy.copy(info),payload)
                with zipfile.ZipFile(candidate) as dst:
                    current=hashes(dst)
                    assert current.keys()==original_hashes.keys()
                    crc_ok=dst.testzip() is None
                    changed=sorted(p for p in current if current[p]!=original_hashes[p])
                out=run('pandoc','-f','epub','-t','plain',str(candidate))
                tokens=re.findall(r'\b(?:NORTH|SOUTH)_TOKEN\b',out)
                result[case]={'crc_ok':crc_ok,'inventory_equal':True,'changed_members':changed,'reader_markers':tokens,'expected_reader_order':tokens==EXPECTED,'declared_spine_match':compare(original,candidate)['matched']}
        assert hashlib.sha256(original.read_bytes()).hexdigest()==retained
        assert result['correct']['expected_reader_order']
        assert result['renamed_ids']['expected_reader_order']
        assert not any(result[k]['expected_reader_order'] for k in ('swapped','omitted','duplicate','nonlinear'))
        assert all(x['crc_ok'] and x['inventory_equal'] for x in result.values())
        assert all(x['declared_spine_match']==x['expected_reader_order'] for x in result.values())
        return {'pandoc':run('pandoc','--version').splitlines()[0], 'source_unchanged':True,'expected_markers':EXPECTED,'cases':result}
if __name__=='__main__':
    print(json.dumps(replay(),indent=2,ensure_ascii=False,sort_keys=True))
