"""Actual Transformers tokenization of fictional prompts; no model weights or API."""
import hashlib
import json
import pathlib
import sys


def digest(data):
    return hashlib.sha256(data).hexdigest()


def render_contract(tokenizer, messages, options):
    text = tokenizer.apply_chat_template(messages, tokenize=False, **options)
    ids = tokenizer.apply_chat_template(messages, tokenize=True, **options)
    assert ids == tokenizer.encode(text, add_special_tokens=False)
    return {"utf8_sha256": digest(text.encode("utf-8")),
            "token_ids_sha256": digest(json.dumps(ids, separators=(",", ":")).encode("ascii")),
            "tokens": len(ids)}


def fixtures():
    return [
        [{"role": "user", "content": "Check 17."}],
        [{"role": "system", "content": "Return a short answer."},
         {"role": "user", "content": "数量是17。"}],
        [{"role": "user", "content": "What is 14+3?"},
         {"role": "assistant", "content": "17."},
         {"role": "user", "content": "Now add 2."}],
    ]


def main(path):
    from examples.chat_token_review import cases_checked, observe, review
    import transformers
    from transformers import AutoTokenizer
    if transformers.__version__ != "4.57.1":
        raise ValueError("Expected Transformers 4.57.1")
    path = pathlib.Path(path)
    expected = {"tokenizer.json": "aeb13307a71acd8fe81861d94ad54ab689df773318809eed3cbe794b4492dae4",
                "tokenizer_config.json": "d5d09f07b48c3086c508b30d1c9114bd1189145b74e982a265350c923acd8101",
                "config.json": "660db3b73d788119c04535e48cf9be5f55bc3100841a718637ae695b442f27dd"}
    actual = {name:digest((path/name).read_bytes()) for name in expected}
    if actual != expected:
        raise ValueError("Pinned tokenizer files differ")
    tokenizer = AutoTokenizer.from_pretrained(path, local_files_only=True, trust_remote_code=False)
    cases = []
    controls = {"approved": {"add_generation_prompt": True, "enable_thinking": False},
                "omitted_thinking": {"add_generation_prompt": True},
                "string_false": {"add_generation_prompt": True, "enable_thinking": "false"},
                "no_generation_prompt": {"add_generation_prompt": False, "enable_thinking": False}}
    for i, messages in enumerate(fixtures()):
        values = {name:render_contract(tokenizer, messages, opts) for name, opts in controls.items()}
        accepted = {name: receipt == values["approved"] for name, receipt in values.items()}
        assert accepted == {"approved":True, "omitted_thinking":False, "string_false":False,
                            "no_generation_prompt":False}
        assert values["omitted_thinking"] == values["string_false"]
        def case(options):
            return {"id": str(i+1), "messages": messages, **options}
        rejected = []
        for name in ("omitted_thinking", "string_false"):
            try:
                cases_checked([case(controls[name])])
            except ValueError:
                rejected.append(name)
            else:
                raise AssertionError("invalid setting accepted")
        approved = observe(tokenizer, [case(controls["approved"])])
        assert review(approved, approved)["matched"]
        changed = observe(tokenizer, [case(controls["no_generation_prompt"])])
        assert not review(approved, changed)["matched"]
        cases.append({"fixture": i+1, "receipts":values, "accepted":accepted,
                      "existing_receipt_refused":rejected,
                      "existing_receipt_changed_prompt_rejected":True})
    print(json.dumps({"revision":"c1899de289a04d12100db370d81485cdf75e47ca",
                      "files": actual, "transformers":transformers.__version__,
                      "cases":cases}, indent=2, sort_keys=True))

if __name__ == "__main__":
    main(sys.argv[1])
