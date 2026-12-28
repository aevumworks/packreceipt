"""Replay two pinned local Qwen tokenizers without weights, using invented messages."""
import argparse
import hashlib
import json
import os
from pathlib import Path

from examples.chat_token_review import observe, review, digest

PINS = {
    "qwen25": {
        "config.json": "215eb99c4955b0c42ea9f6e0980d922c228950c5dbc09bde6dc451fbba4d21f3",
        "special_tokens_map.json": "76862e765266b85aa9459767e33cbaf13970f327a0e88d1c65846c2ddd3a1ecd",
        "tokenizer.json": "a8506e7111b80c6d8635951a02eab0f4e1a8e4e5772da83846579e97b16f61bf",
        "tokenizer_config.json": "6a14243f0ae04884e597b3f032c05e15de9f417318fdcac24ab4e2680e691430"},
    "qwen3": {
        "config.json": "d443f9cfc878a105bd075083230394623e477574e47061784744534361214d00",
        "special_tokens_map.json": "76862e765266b85aa9459767e33cbaf13970f327a0e88d1c65846c2ddd3a1ecd",
        "tokenizer.json": "e7a95fce95bf5b0946d0ddb3f9d7caa030b7e850bbe92b0edb26bcf563e9f3d5",
        "tokenizer_config.json": "7c5194eecfd95a4dcbd6b4b502af785d2541fd65a388d1cae7ad43693c67b802"}}


def suite():
    messages = [
        [{"role": "user", "content": "Hello, world."}],
        [{"role": "user", "content": "请解释缓存。"}],
        [{"role": "system", "content": "Answer briefly."}, {"role": "user", "content": "3 + 5?"}],
        [{"role": "user", "content": "A?"}, {"role": "assistant", "content": "B"}, {"role": "user", "content": "C?"}],
    ]
    return [{"id": f"case-{i}-gen{int(gen)}-think{int(think)}", "messages": m,
             "add_generation_prompt": gen, "enable_thinking": think}
            for i, m in enumerate(messages) for gen in (False, True) for think in (False, True)]


def replay(root):
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["TRANSFORMERS_OFFLINE"] = "1"
    from transformers import AutoTokenizer
    def load(key):
        folder = root / key
        for name, expected in PINS[key].items():
            path = folder / name
            if path.stat().st_size > 20_000_000 or hashlib.sha256(path.read_bytes()).hexdigest() != expected:
                raise ValueError("tokenizer artifact pin mismatch")
        return AutoTokenizer.from_pretrained(str(folder.resolve()), local_files_only=True, trust_remote_code=False)
    a, b = load("qwen25"), load("qwen3")
    source = [json.loads((root / k / "tokenizer.json").read_text()) for k in ("qwen25", "qwen3")]
    ma, mb = [x["model"] for x in source]
    def merges(m):
        return [tuple(x.split(" ", 1)) if isinstance(x, str) else tuple(x) for x in m["merges"]]
    vocab_equal = ma["vocab"] == mb["vocab"]
    merges_equal = merges(ma) == merges(mb)
    plain = ["Hello, world.", "建筑图纸", "東京", "🙂", "A\nB", "café", " 12345 ", "<think>", "</think>"]
    checks = [{"id": i, "same": a.encode(s, add_special_tokens=False) == b.encode(s, add_special_tokens=False),
               "left_count": len(a.encode(s, add_special_tokens=False)),
               "right_count": len(b.encode(s, add_special_tokens=False))} for i, s in enumerate(plain)]
    approved = observe(b, suite())
    repeated = observe(b, suite())
    legacy_template = observe(b, suite(), template=a.chat_template)
    wrong = review(approved, legacy_template)
    differing = sorted({x["id"] for x in wrong["issues"]})
    assert vocab_equal and merges_equal and review(approved, repeated)["matched"] and differing
    return {"pins": PINS, "vocab_equal": vocab_equal, "vocab_size": len(ma["vocab"]),
            "ordered_merges_equal": merges_equal, "merges_count": len(ma["merges"]),
            "plain_controls": checks, "approved_qwen3": approved,
            "same_tokenizer_legacy_template": legacy_template,
            "exact_repeat_passed": True, "legacy_template_differing_case_count": len(differing),
            "legacy_template_receipt": wrong}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("tokenizer_root", type=Path)
    args = p.parse_args()
    print(json.dumps(replay(args.tokenizer_root), ensure_ascii=False, indent=2))
