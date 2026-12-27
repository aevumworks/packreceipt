"""Read-only declared foreign-key and integrity receipt for settled SQLite files."""
import argparse
from collections import defaultdict
from contextlib import closing
import hashlib
import json
from pathlib import Path
import re
import sqlite3
import stat
import sys

LIMIT=32*1024*1024
ACTIONS={"NO ACTION","RESTRICT","CASCADE","SET NULL","SET DEFAULT"}


def unique(pairs):
    result={}
    for k,v in pairs:
        if k in result:raise ValueError("duplicate JSON member")
        result[k]=v
    return result


def identifier(x):
    if not isinstance(x,str) or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{0,127}",x):
        raise ValueError("explicit ASCII identifier required")
    return x


def relation(row):
    if not isinstance(row,dict) or set(row)!={"parent","columns","on_update","on_delete"}:
        raise ValueError("foreign-key declaration shape")
    parent=identifier(row["parent"])
    cols=row["columns"]
    if not isinstance(cols,list) or not 1<=len(cols)<=16:
        raise ValueError("explicit foreign-key columns required")
    pairs=[]
    for pair in cols:
        if not isinstance(pair,list) or len(pair)!=2:raise ValueError("foreign-key column pair")
        pairs.append(tuple(map(identifier,pair)))
    if row["on_update"] not in ACTIONS or row["on_delete"] not in ACTIONS:
        raise ValueError("foreign-key action outside scope")
    return (parent,tuple(pairs),row["on_update"],row["on_delete"])


def contract(data):
    if not isinstance(data,dict) or set(data)!={"tables"} or not isinstance(data["tables"],dict) or not 1<=len(data["tables"])<=128:
        raise ValueError("expected table inventory")
    expected={}
    for table,rels in data["tables"].items():
        identifier(table)
        if not isinstance(rels,list) or len(rels)>128:raise ValueError("foreign-key inventory budget")
        expected[table]=sorted(map(relation,rels))
    if any(r[0] not in expected for rels in expected.values() for r in rels):
        raise ValueError("reference outside approved table inventory")
    return expected


def settled(path):
    if path.is_symlink() or not path.is_file():raise ValueError("ordinary database required")
    info=path.stat()
    if not stat.S_ISREG(info.st_mode) or not 100<=info.st_size<=LIMIT:
        raise ValueError("database byte budget")
    if any(Path(str(path)+suffix).exists() or Path(str(path)+suffix).is_symlink()
           for suffix in ("-wal","-shm","-journal")):
        raise ValueError("database has sidecar")
    with path.open("rb") as f:head=f.read(100)
    if head[:16]!=b"SQLite format 3\x00" or head[18:20]!=b"\x01\x01":
        raise ValueError("settled rollback-mode SQLite file required")
    return info.st_dev,info.st_ino,info.st_size,info.st_mtime_ns,info.st_ctime_ns


def review(path,approved):
    if sqlite3.sqlite_version_info<(3,37,0):raise ValueError("requires SQLite table_list support")
    wanted=contract(approved)
    path=Path(path);before=settled(path)
    with path.open("rb") as f:
        raw=f.read(LIMIT+1)
    if len(raw)!=before[2] or settled(path)!=before:
        raise ValueError("database snapshot changed")
    artifact_sha256=hashlib.sha256(raw).hexdigest()
    del raw
    with closing(sqlite3.connect(path.resolve().as_uri()+"?mode=ro&immutable=1",uri=True)) as db:
        db.execute("PRAGMA query_only=ON")
        db.execute("PRAGMA trusted_schema=OFF")
        ticks=0
        def budget():
            nonlocal ticks
            ticks+=1
            return int(ticks>100000)
        db.set_progress_handler(budget,1000)
        all_tables=db.execute("PRAGMA table_list").fetchmany(131)
        selected=[row for row in all_tables if row[0]=="main" and not row[1].lower().startswith("sqlite_")]
        if len(all_tables)>=131 or len(selected)>128 or any(r[2]!="table" for r in selected):
            raise ValueError("ordinary bounded tables required")
        actual={}
        for table_row in selected:
            name=identifier(table_row[1]);groups=defaultdict(list)
            rows=db.execute("SELECT * FROM pragma_foreign_key_list(?)",(name,)).fetchmany(2049)
            if len(rows)>2048:raise ValueError("foreign-key component budget")
            for row in rows:
                groups[row[0]].append(row)
            relations=[]
            for group in groups.values():
                group.sort(key=lambda row:row[1])
                if any(row[1]!=i or row[2]!=group[0][2] or row[5:]!=group[0][5:] or row[7]!="NONE" for i,row in enumerate(group)):
                    raise ValueError("unsupported foreign-key grouping")
                relations.append(relation({"parent":group[0][2],"columns":[[row[3],row[4]] for row in group],
                                           "on_update":group[0][5],"on_delete":group[0][6]}))
            actual[name]=sorted(relations)
        integrity=db.execute("PRAGMA integrity_check(1)").fetchall()==[("ok",)]
        violations=db.execute("PRAGMA foreign_key_check").fetchmany(10001)
        if len(violations)>10000:raise ValueError("violation count budget")
        mismatch=sum(actual.get(t)!=wanted.get(t) for t in actual.keys()|wanted.keys())
    if settled(path)!=before:raise ValueError("database snapshot changed")
    return {"matched":integrity and not violations and not mismatch,
            "artifact_sha256":artifact_sha256,"integrity_ok":integrity,"foreign_key_violations":len(violations),
            "declared_relations_match":not mismatch,"tables_with_declaration_difference":mismatch,
            "approved_tables":len(wanted),"observed_tables":len(actual),"sqlite_version":sqlite3.sqlite_version}


def run(database, contract_path, expected_contract_sha256=None):
    try:
        with contract_path.open("rb") as f:raw=f.read(128*1024+1)
        if not raw or len(raw)>128*1024:raise ValueError("contract budget")
        digest=hashlib.sha256(raw).hexdigest()
        if expected_contract_sha256 is not None and digest!=expected_contract_sha256:
            raise ValueError("approved contract hash mismatch")
        r=review(database,json.loads(raw.decode("utf8"),object_pairs_hook=unique))
        r["contract_sha256"]=digest
    except (OSError,ValueError,TypeError,KeyError,sqlite3.Error,RecursionError):
        print("SQLite foreign-key evidence unavailable",file=sys.stderr)
        return 2
    print(json.dumps(r,sort_keys=True));return int(not r["matched"])


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("database",type=Path);p.add_argument("contract",type=Path)
    p.add_argument("--require-contract-sha256",help="independently approved exact contract bytes")
    a=p.parse_args()
    return run(a.database,a.contract,a.require_contract_sha256)


if __name__=="__main__":raise SystemExit(main())
