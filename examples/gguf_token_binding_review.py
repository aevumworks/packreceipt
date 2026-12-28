"""Read selected token bindings from an exact, independently pinned GGUF header."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import stat
from packreceipt.core import is_link
from packreceipt.gguf_header_review import Parser,inspect_bytes,MAX_HEADER

ROLES={"tokenizer.ggml.bos_token_id","tokenizer.ggml.eos_token_id",
       "tokenizer.ggml.padding_token_id","tokenizer.ggml.eot_token_id",
       "tokenizer.ggml.eom_token_id","tokenizer.ggml.unknown_token_id",
       "tokenizer.ggml.separator_token_id"}


def extract(data, file_size, pin, token_ids):
    if (not isinstance(token_ids,list) or not 1<=len(token_ids)<=128
            or any(type(i) is not int or i<0 or i>=2_000_000 for i in token_ids)
            or len(token_ids)!=len(set(token_ids))):
        raise ValueError("unique bounded token IDs required")
    if not isinstance(data,bytes) or len(data)>MAX_HEADER:
        raise ValueError("header size outside budget")
    info=inspect_bytes(data,file_size)
    if info["header_sha256"]!=pin or info["header_bytes"]!=len(data):
        raise ValueError("exact pinned header required")
    p=Parser(io.BytesIO(data),len(data))
    p.take(4);p.number("I");p.number("Q");count=p.number("Q")
    selected=set(token_ids)
    tokens={};types={};roles={};vocab=type_count=None
    for _ in range(count):
        key=p.string(maximum=65536);t=p.number("I")
        if key in ROLES:
            if t!=4:raise ValueError("role ID must be uint32")
            roles[key]=p.number("I")
        elif key=="tokenizer.ggml.tokens":
            if t!=9 or p.number("I")!=8:raise ValueError("token array type")
            vocab=p.number("Q")
            if not 1<=vocab<=2_000_000:raise ValueError("token count")
            for i in range(vocab):
                n=p.number("Q")
                if i in selected:
                    raw=p.take(n)
                    raw.decode("utf-8")
                    tokens[i]=hashlib.sha256(raw).hexdigest()
                else:p.skip(n)
        elif key=="tokenizer.ggml.token_type":
            if t!=9 or p.number("I")!=5:raise ValueError("token-type array type")
            type_count=p.number("Q")
            if not 1<=type_count<=2_000_000:raise ValueError("token-type count")
            for i in range(type_count):
                if i in selected:types[i]=p.number("i")
                else:p.skip(4)
        else:p.value(t,False)
    if vocab is None or type_count!=vocab or set(tokens)!=set(token_ids) or set(types)!=set(token_ids):
        raise ValueError("incomplete selected token bindings")
    if any(v>=vocab for v in roles.values()):raise ValueError("role outside vocabulary")
    return {"header_sha256":pin,"vocabulary_count":vocab,"declared_role_ids":roles,
            "tokens":[{"id":i,"utf8_sha256":tokens[i],"token_type":types[i]} for i in sorted(token_ids)],
            "scope":"declarations_only_not_runtime_stop_policy"}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("header",type=Path);p.add_argument("--declared-file-size",type=int,required=True)
    p.add_argument("--require-header-sha256",required=True)
    p.add_argument("--token-id",type=int,action="append",required=True)
    a=p.parse_args()
    try:
        info=a.header.lstat()
        if is_link(info) or not stat.S_ISREG(info.st_mode):raise ValueError("ordinary header required")
        with a.header.open("rb") as f:data=f.read(MAX_HEADER+1)
        result=extract(data,a.declared_file_size,a.require_header_sha256,a.token_id)
    except (ValueError,OSError,UnicodeError,RecursionError) as e:
        p.exit(2,"Invalid, unsupported or unpinned header evidence.\n")
    print(json.dumps(result,sort_keys=True))
    return 0


if __name__=="__main__":raise SystemExit(main())
