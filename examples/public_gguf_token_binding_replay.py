"""Actual pinned Qwen quantized headers; compare independent native GGUFReader."""
import argparse
import gc
import hashlib
import json
from pathlib import Path
import tempfile
from examples.public_gguf_header_replay import PINS
from examples.gguf_token_binding_review import extract,ROLES

TOKENS={151643:"<|endoftext|>",151645:"<|im_end|>"}

def replay(root):
    from gguf import GGUFReader
    rows=[]
    with tempfile.TemporaryDirectory() as d:
        for key,pin in PINS.items():
            data=(root/(key+".exact")).read_bytes()
            result=extract(data,pin["size"],pin["sha"],list(TOKENS))
            # Exact header with sparse invented tensor placeholders only.
            file=Path(d)/(key+".sparse")
            with file.open("wb") as f:f.write(data);f.truncate(pin["size"])
            reader=GGUFReader(file)
            native={}
            for k in ROLES:
                if k in reader.fields:
                    field=reader.fields[k]
                    native[k]=int(field.parts[field.data[0]][0])
            assert native==result["declared_role_ids"]
            tokens=reader.fields["tokenizer.ggml.tokens"]
            types=reader.fields["tokenizer.ggml.token_type"]
            for binding in result["tokens"]:
                ident=binding["id"]
                raw=tokens.parts[tokens.data[ident]].tobytes()
                assert raw.decode()==TOKENS[ident]
                assert hashlib.sha256(raw).hexdigest()==binding["utf8_sha256"]
                assert int(types.parts[types.data[ident]][0])==binding["token_type"]==3
            assert result["declared_role_ids"]["tokenizer.ggml.eos_token_id"]==151645
            assert result["declared_role_ids"]["tokenizer.ggml.padding_token_id"]==151643
            del tokens,types,reader;gc.collect();file.unlink()
            rows.append({"variant":key,"receipt":result,"native_matches":2})
        assert rows[0]["receipt"]["tokens"]==rows[1]["receipt"]["tokens"]
        assert rows[0]["receipt"]["declared_role_ids"]==rows[1]["receipt"]["declared_role_ids"]
    return {"variants":rows,"declared_marker_spellings":TOKENS,
            "inference_executed":False,"runtime_eog_set_inferred":False}

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("header_dir",type=Path)
    print(json.dumps(replay(p.parse_args().header_dir),indent=2,sort_keys=True))
