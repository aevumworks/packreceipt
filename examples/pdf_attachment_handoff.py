"""Actual synthetic PDF attachment acceptance and independent ZIP transport replay."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile

from packreceipt.core import scan
from examples.zip_manifest_review import compare


def semantic(sheet, approved, candidate):
    proc=subprocess.run([sys.executable,"-B","-m","examples.attachment_delivery_review",
                         str(approved),str(candidate),"--check","catalog","--check","page"],
                        cwd=sheet,capture_output=True,timeout=30)
    if proc.returncode not in (0,1):
        raise RuntimeError("required PDF review unavailable")
    report=json.loads(proc.stdout)
    return {"exit":proc.returncode,"scopes":{k:v["status"] for k,v in report["checks"].items()}}


def replay(sheet):
    import pymupdf
    from pypdf import PdfReader
    with TemporaryDirectory(prefix="pdf-handoff-") as tmp:
        root=Path(tmp);good=root/"good";moved=root/"moved";good.mkdir();moved.mkdir()
        approved=good/"evidence.pdf";changed=moved/"evidence.pdf"
        with pymupdf.open() as doc:
            for i in range(2):
                p=doc.new_page(width=200,height=150)
                p.insert_text((20,30),f"SYNTHETIC EVIDENCE {i+1}")
            doc.embfile_add("data",b"{}","data.json")
            doc.save(approved)
        with pymupdf.open(approved) as doc:
            payload=doc.embfile_get("data");doc.embfile_del("data")
            page=doc[1];page.add_file_annot((40,50),payload,"data.json")
            doc.save(changed)
        with pymupdf.open(approved) as a,pymupdf.open(changed) as b:
            if [p.get_pixmap(annots=False).samples for p in a]!=[p.get_pixmap(annots=False).samples for p in b]:
                raise RuntimeError("fixture base pixels differ")
        # Independent parser establishes original and relocated payload identity.
        a,b=PdfReader(approved),PdfReader(changed)
        if (a.attachments["data"]!=[b"{}"] or b.attachments
                or b.pages[1]["/Annots"][0].get_object()["/FS"]["/EF"]["/F"].get_data()!=b"{}"):
            raise RuntimeError("independent PDF evidence mismatch")
        for f in (good,moved):(f/"guide.txt").write_bytes(b"Synthetic evidence guide\n")
        matrix={}
        for name,stage,pdf,guide,compression,wanted in (
            ("approved",good,approved,b"Synthetic evidence guide\n",ZIP_STORED,(0,True,0)),
            ("repacked",good,approved,b"Synthetic evidence guide\n",ZIP_DEFLATED,(0,True,0)),
            ("relocated_before_freeze",moved,changed,b"Synthetic evidence guide\n",ZIP_DEFLATED,(1,True,1)),
            ("relocated_after_freeze",good,changed,b"Synthetic evidence guide\n",ZIP_DEFLATED,(0,False,1)),
            ("guide_missing_after_freeze",good,approved,None,ZIP_DEFLATED,(0,False,0)),
            ("guide_changed_after_freeze",good,approved,b"Different evidence guide\n",ZIP_DEFLATED,(0,False,0))):
            producer=semantic(sheet,approved,stage/"evidence.pdf")
            # Deliberately freeze even the rejected fixture as a counterfactual,
            # demonstrating why a successful transfer is not semantic approval.
            manifest=scan(stage)
            archive=root/(name+".zip")
            with ZipFile(archive,"w",compression=compression) as z:
                z.write(pdf,"evidence.pdf")
                if guide is not None:z.writestr("guide.txt",guide)
            before=archive.read_bytes()
            transport=compare(manifest,archive)
            with ZipFile(archive) as z:
                crc=z.testzip() is None
                # Only this known synthetic entry, never arbitrary extraction.
                received=root/(name+".pdf");received.write_bytes(z.read("evidence.pdf"))
            recipient=semantic(sheet,approved,received)
            actual=(producer["exit"],transport["matched"],recipient["exit"])
            if actual!=wanted or not crc or before!=archive.read_bytes():
                raise RuntimeError("unexpected independent acceptance matrix")
            matrix[name]={"producer":producer,"transport_matched":transport["matched"],
                          "transport_issues":transport["issues"],"archive_crc_ok":crc,
                          "recipient":recipient}
        return {"base_pdf_pixels_equal":True,"relocated_payload_equal":True,"cases":matrix}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--sheetrelink-root",type=Path,required=True)
    a=p.parse_args()
    print(json.dumps(replay(a.sheetrelink_root.resolve()),sort_keys=True,indent=2))


if __name__=="__main__":main()
