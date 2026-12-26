"""Compare declared business-key to rowid mappings in settled local SQLite copies."""
import argparse
from contextlib import closing
import json
from pathlib import Path
import re
import sqlite3

MAX_ROWS = 100000


def mapping(rows):
    result = {}
    for n, (key,rowid) in enumerate(rows,1):
        if (n>MAX_ROWS or not isinstance(key,str) or not key.strip() or key in result
                or type(rowid) is not int or not -(1<<63)<=rowid<(1<<63)):
            raise ValueError("invalid key, rowid or row count")
        result[key]=(n,rowid)
    if len({v[1] for v in result.values()})!=len(result):
        raise ValueError("nonunique rowid")
    return result


def reference(path):
    if path.stat().st_size>4*1024*1024:
        raise ValueError("reference budget exceeded")
    data=json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data,list) or not data or any(not isinstance(r,list) or len(r)!=2 for r in data):
        raise ValueError("expected nonempty array of [literal key, rowid] pairs")
    return mapping(data)


def read_db(path,table,key):
    for name in (table,key):
        if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{0,127}",name):
            raise ValueError("require simple identifiers")
    if (not path.is_file() or path.stat().st_size>64*1024*1024
            or any(Path(str(path)+suffix).exists() for suffix in ("-wal","-shm","-journal"))):
        raise ValueError("expected a small settled copy without sidecars")
    # Immutable mode is only for an independently settled copy, never a live DB.
    with closing(sqlite3.connect(path.resolve().as_uri()+"?mode=ro&immutable=1",uri=True)) as c:
        c.execute("PRAGMA trusted_schema=OFF")
        c.execute("PRAGMA query_only=ON")
        tables=c.execute("PRAGMA main.table_list").fetchall()
        if not any(r[0]=="main" and r[1]==table and r[2]=="table" and r[4]==0 for r in tables):
            raise ValueError("expected a regular rowid table")
        cols=c.execute(f'PRAGMA main.table_xinfo("{table}")').fetchall()
        names={r[1].lower() for r in cols}
        if not any(r[1]==key and r[6]==0 for r in cols) or names & {"rowid","_rowid_","oid"}:
            raise ValueError("missing ordinary key or shadowed rowid alias")
        return mapping(c.execute(f'SELECT "{key}", rowid FROM main."{table}" ORDER BY rowid LIMIT ?', (MAX_ROWS+1,)))


def review(approved,path,table,key):
    before=reference(approved);after=read_db(path,table,key);issues=[]
    for k,(row,expected) in before.items():
        if k not in after:
            issues.append({"reference_row":row,"status":"missing"})
        elif after[k][1]!=expected:
            issues.append({"reference_row":row,"database_row":after[k][0],"status":"rowid_changed"})
    issues.extend({"database_row":row,"status":"extra"} for k,(row,_) in after.items() if k not in before)
    return {"matched":not issues,"reference_rows":len(before),"database_rows":len(after),"issues":issues}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("reference",type=Path);p.add_argument("database",type=Path)
    p.add_argument("--table",required=True);p.add_argument("--key",required=True)
    a=p.parse_args()
    try:
        result=review(a.reference,a.database,a.table,a.key)
    except (OSError,ValueError,TypeError,sqlite3.Error):
        print(json.dumps({"matched":None,"status":"review_unavailable"}))
        return 2
    print(json.dumps(result))
    return int(not result["matched"])


if __name__=="__main__":
    raise SystemExit(main())
