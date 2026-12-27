"""Replay workbook data, stored declarations and exact delivery bytes independently."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile

from packreceipt.core import scan
from examples.zip_manifest_review import compare

GUIDE = b"Fictional report guide\n"
ROWS = [["ID", "Status", "Count"], ["R01", "Ready", 1],
        ["R02", "Hold", 2], ["R03", "Ready", 3]]


def review(batch, approved, candidate):
    proc = subprocess.run([sys.executable, "-S", "-B", "-m", "examples.xlsx_declaration_receipt",
                           str(approved), str(candidate), "--sheet", "Report",
                           "--check", "autofilter", "--check", "print-scope",
                           "--normalize-filter-defaults"],
                          cwd=batch, capture_output=True, timeout=30)
    if proc.returncode not in (0, 1, 2):
        raise RuntimeError("workbook declaration invocation failed")
    result = json.loads(proc.stdout)
    return {"exit": proc.returncode,
            "checks": {name: part["status"] for name, part in result["checks"].items()}}


def replay(batch):
    import openpyxl as ox
    import pandas as pd
    from openpyxl.worksheet.filters import CustomFilter, CustomFilters
    with TemporaryDirectory(prefix="xlsx-declaration-delivery-") as tmp:
        root = Path(tmp)
        folders = {}
        for name in ("approved", "changed", "unsupported", "repacked"):
            folders[name] = root / name
            folders[name].mkdir()
            (folders[name] / "guide.txt").write_bytes(GUIDE)
        def file(name):
            return folders[name] / "report.xlsx"
        w = ox.Workbook(); s = w.active; s.title = "Report"
        for row in ROWS:
            s.append(row)
        s.auto_filter.ref = "A1:C4"; s.auto_filter.add_filter_column(1, ["Ready"])
        s.print_area = "A1:C4"; w.save(file("approved")); w.close()
        w = ox.load_workbook(file("approved")); s = w["Report"]
        s.auto_filter.filterColumn[0].filters.filter = ["Hold"]
        s.print_area = "A1:C3"; w.save(file("changed"))
        col = s.auto_filter.filterColumn[0]; col.filters = None
        col.customFilters = CustomFilters(customFilter=[CustomFilter(operator="equal", val="Hold")])
        w.save(file("unsupported")); w.close()
        # A workbook is itself ZIP: packaging-only rewrite keeps all internal bytes.
        with ZipFile(file("approved")) as src, ZipFile(file("repacked"), "w", compression=ZIP_STORED) as dst:
            for name in src.namelist():
                dst.writestr(name, src.read(name))
        with ZipFile(file("approved")) as a, ZipFile(file("repacked")) as b:
            if a.namelist() != b.namelist() or any(a.read(n) != b.read(n) for n in a.namelist()):
                raise RuntimeError("internal package members differ")
        if file("approved").read_bytes() == file("repacked").read_bytes():
            raise RuntimeError("expected a package-only byte difference")
        reference = pd.read_excel(file("approved"), sheet_name="Report")
        cases = (
            ("accepted", "approved", "approved", GUIDE, (0, True, 0)),
            ("changed_before_freeze", "changed", "changed", GUIDE, (1, True, 1)),
            ("changed_after_freeze", "approved", "changed", GUIDE, (0, False, 1)),
            ("unsupported_before_freeze", "unsupported", "unsupported", GUIDE, (2, True, 2)),
            ("repack_after_freeze", "approved", "repacked", GUIDE, (0, False, 0)),
            ("repack_reviewed_before_freeze", "repacked", "repacked", GUIDE, (0, True, 0)),
            ("guide_missing", "approved", "approved", None, (0, False, 0)),
        )
        output = {}
        for key, stage, delivery, guide, expected in cases:
            sender = review(batch, file("approved"), file(stage))
            manifest = scan(folders[stage])
            archive = root / (key + ".zip")
            with ZipFile(archive, "w", compression=ZIP_DEFLATED) as z:
                z.write(file(delivery), "report.xlsx")
                if guide is not None:
                    z.writestr("guide.txt", guide)
            before = archive.read_bytes()
            transport = compare(manifest, archive)
            with ZipFile(archive) as z:
                crc_ok = z.testzip() is None
                # Only consume the known synthetic member, no arbitrary extraction.
                candidate = root / (key + ".xlsx")
                candidate.write_bytes(z.read("report.xlsx"))
            receiver = review(batch, file("approved"), candidate)
            pd.testing.assert_frame_equal(reference, pd.read_excel(candidate, sheet_name="Report"))
            if (sender["exit"], transport["matched"], receiver["exit"]) != expected or not crc_ok or before != archive.read_bytes():
                raise RuntimeError("unexpected acceptance matrix")
            output[key] = {"sender": sender, "transport_matched": transport["matched"],
                           "transport_issues": transport["issues"], "archive_crc_ok": crc_ok,
                           "recipient": receiver, "dataframe_equal": True,
                           "all_three_gates_pass": sender["exit"] == receiver["exit"] == 0 and transport["matched"]}
        return {"records":len(reference), "count_total":int(reference.Count.sum()),
                "repacked_inner_member_bytes_equal":True, "repacked_workbook_bytes_equal":False,
                "cases":output}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--batchreceipt-root", type=Path, required=True)
    a = p.parse_args()
    print(json.dumps(replay(a.batchreceipt_root.resolve()), sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
