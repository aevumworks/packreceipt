import io,unittest,json
from pathlib import Path
from zipfile import ZipFile
from packreceipt.markdown_delivery_review import review
try:
    import markdown_it
except ImportError:
    markdown_it=None

def archive(files):
    b=io.BytesIO()
    with ZipFile(b,'w') as z:
        for name,data in files.items():z.writestr('src/'+name,data)
    return b.getvalue()

@unittest.skipIf(markdown_it is None,'optional Markdown parser')
class TestReview(unittest.TestCase):
    def test_local_paths_and_unchecked(self):
        raw=archive({'README.md':'[guide](docs/Guide.md#x)\n\n![icon](docs/a%20b.png)\n\n[site](https://example.com)\n\n[heading](#x)\n\n`[code](not-a-path)`','docs/Guide.md':'# Guide','docs/a b.png':'image fixture','fixture/README.md':'[frozen](absent.md)'})
        r=review(dict(root='src',documents=['README.md']),raw)
        self.assertTrue(r['matched']);self.assertEqual(r['local_references'],2);self.assertEqual(r['fragments_unchecked'],2)
        self.assertEqual(r['external_or_absolute_unchecked'],1);self.assertEqual(r['unselected_markdown'],['docs/Guide.md','fixture/README.md'])
    def test_case_sensitive_and_missing_scope(self):
        raw=archive({'README.md':'[guide](docs/guide.md)','docs/Guide.md':'# Guide'})
        r=review(dict(root='src',documents=['README.md','Missing.md']),raw)
        self.assertFalse(r['matched']);self.assertEqual(r['missing_documents'],['Missing.md']);self.assertEqual(r['findings'][0]['target'],'docs/guide.md')
    def test_reference_and_parent(self):
        raw=archive({'docs/Guide.md':'[entry][home]\n\n[home]: ../README.md','README.md':'# Entry'})
        r=review(dict(root='src',documents=['docs/Guide.md']),raw)
        self.assertTrue(r['matched']);self.assertEqual(r['local_references'],1)
    def test_declared_root(self):
        raw=archive({'README.md':'# Entry'})
        with self.assertRaises(ValueError):review(dict(root='wrong',documents=['README.md']),raw)
class CorpusEvidence(unittest.TestCase):
    def test_explicit_scope(self):
        root=Path(__file__).resolve().parents[1]/'examples'
        plan=json.loads((root/'markdown-delivery-corpus.json').read_text())
        report=json.loads((root/'markdown-delivery-corpus-observed.json').read_text())
        self.assertEqual(report['repositories'],len(plan))
        self.assertEqual(report['documents'],sum(len(p['plan']['documents']) for p in plan.values()))
        for row in report['rows']:
            spec=plan[row['repo']]
            self.assertEqual(row['archive_sha256'],spec['archive_sha256'])
            self.assertEqual(row['documents'],len(spec['plan']['documents']))
            self.assertTrue(row['matched'])
        self.assertEqual([r['unselected'] for r in report['rows'] if r['unselected']],[['fixture/README.md']])
if __name__=='__main__':unittest.main()
