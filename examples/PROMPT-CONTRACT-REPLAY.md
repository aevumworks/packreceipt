# Prompt contract replay (Qwen3-0.6B)

A successfully delivered tokenizer package is not proof that an application
renders the intended prompt. A caller can omit a flag or pass the string
`"false"` rather than a Boolean, even with byte-identical artifacts.

This offline check uses the actual Transformers 4.57.1 tokenizer and chat
template, with three fictional single-/multi-turn conversations. Compare
the rendered UTF-8 digest and the ordered token-ID digest against a separately
approved receipt for `add_generation_prompt=True, enable_thinking=False`.
All three approved controls match; all nine altered settings differ.
The string "false" matches the omitted setting, not Boolean false.
The existing [chat token receipt](CHAT-TOKEN-REVIEW.md) rejects all six omitted/string
inputs before rendering and rejects all three valid-but-changed generation prompts.
The three counts are 17/27/38 tokens (approved), 13/23/34 (omitted or string
false), and 10/20/31 (no generation prompt). It also checks that direct
template tokenization equals encoding the rendered text without added tokens.

## Reproduce

From the [pinned Qwen3-0.6B model repository](https://huggingface.co/Qwen/Qwen3-0.6B/tree/c1899de289a04d12100db370d81485cdf75e47ca),
download only tokenizer.json, tokenizer_config.json and config.json
to a local folder. No model weights, model execution, external prompt
transmission, or hosted inference is needed. The replay checks every file's
SHA-256 before loading local artifacts with remote code disabled.

```sh
python -m pip install transformers==4.57.1 jinja2==3.1.6
python -B -m examples.public_prompt_contract_replay /path/to/tokenizer > replay.json
python -c "import json; assert json.load(open('replay.json')) == json.load(open('examples/public-prompt-contract-observed.json'))"
```

This pins the three specific fixtures, software version, and file bytes.
It is not a general model compatibility or reasoning-quality claim, and it
does not establish that a model will obey the thinking flag during inference.
