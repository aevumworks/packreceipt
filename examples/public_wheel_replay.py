"""Read-only replay of pinned public PyPI wheels already downloaded locally."""
import argparse
from email.parser import BytesParser
import hashlib
import json
from pathlib import Path
import zipfile

from scripts.wheel_record import review as review_record
from scripts.wheel_tag_review import review_archive as review_tags

MANIFEST=Path(__file__).with_name("public-wheel-observed.json")


def replay(folder):
    # Independent reference parser; no wheel is installed or imported.
    from packaging.tags import parse_tag
    from packaging.utils import parse_wheel_filename
    rows=json.loads(MANIFEST.read_text(encoding="utf-8"))
    for row in rows:
        name=row["filename"]
        path=Path(folder)/name
        with path.open("rb") as stream:
            data=stream.read(row["size"]+1)
        if len(data)!=row["size"] or hashlib.sha256(data).hexdigest()!=row["sha256"]:
            raise ValueError("pinned artifact mismatch: "+name)
        import io
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            got=review_tags(z,name)
            record=review_record(z)
            member,=[n for n in z.namelist() if n.endswith(".dist-info/WHEEL")]
            internal=sorted({str(tag) for t in BytesParser().parsebytes(z.read(member)).get_all("Tag")
                             for tag in parse_tag(t)})
            expected=sorted(map(str,parse_wheel_filename(name)[3]))
        if (got!=row["receipt"] or record!=row["record"]
                or got["filename_tags"]!=expected or got["metadata_tags"]!=internal):
            raise ValueError("observed evidence changed: "+name)
    return {"verified_wheels":len(rows),"total_bytes":sum(r["size"] for r in rows),
            "file_entries":sum(r["record"]["archive_members"] for r in rows),
            "directory_entries":sum(r["record"]["directory_entries"] for r in rows)}


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder",type=Path)
    print(json.dumps(replay(parser.parse_args().folder),sort_keys=True))
