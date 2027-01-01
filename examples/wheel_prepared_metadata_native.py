import contextlib, io, json, tempfile, os, zipfile
from pathlib import Path
from email.parser import BytesParser
from setuptools import build_meta
from wheel_prepared_metadata_receipt import review

def run():
    results=[]
    for editable in (False,True):
        for values in (['Graphviz'],['Graphviz','Ghostscript'],['Graphviz','Graphviz']):
            for parent in (False,True):
                with tempfile.TemporaryDirectory() as d,contextlib.redirect_stdout(io.StringIO()),contextlib.redirect_stderr(io.StringIO()):
                    old=Path.cwd();os.chdir(d)
                    try:
                        Path('src/forecast').mkdir(parents=True);Path('src/forecast/__init__.py').write_text('')
                        Path('pyproject.toml').write_text('[build-system]\nrequires=["setuptools"]\nbuild-backend="setuptools.build_meta"\n[project]\nname="forecast"\nversion="1.0"\n')
                        root=Path(d,'prepared');root.mkdir();out=Path(d,'wheel');out.mkdir()
                        prepare=build_meta.prepare_metadata_for_build_editable if editable else build_meta.prepare_metadata_for_build_wheel
                        build=build_meta.build_editable if editable else build_meta.build_wheel
                        info=root/prepare(str(root));meta=info/'METADATA';base=meta.read_bytes()
                        pos=base.index(b'\n')+1;meta.write_bytes(base[:pos]+b''.join(('Requires-External: '+v+'\n').encode() for v in values)+base[pos:])
                        prepared=meta.read_bytes()
                        name=build(str(out),metadata_directory=str(root if parent else info))
                        with zipfile.ZipFile(out/name) as z:
                            m=[n for n in z.namelist() if n.endswith('.dist-info/METADATA')]
                            assert len(m)==1
                            actual=BytesParser().parsebytes(z.read(m[0])).get_all('Requires-External',[])
                        try:
                            receipt=review(prepared,out/name);status="pass" if receipt["matched"] else "review"
                        except ValueError:
                            status="unavailable"
                        assert status==("unavailable" if not editable and parent else "review" if editable and not parent else "pass")
                        results.append(dict(editable=editable,parent=parent,expected=values,actual=actual,metadata_member=m[0],status=status))
                    finally:os.chdir(old)
    return results
if __name__=='__main__':print(json.dumps(run(),sort_keys=True,indent=2))
