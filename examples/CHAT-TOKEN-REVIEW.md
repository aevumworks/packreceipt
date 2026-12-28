# Verify a model's chat prompt token sequence before deployment

Checking only vocabulary size, token IDs or an ordinary string encoding
cannot establish that the chat template produced the intended input.

Two exact public tokenizer artifacts were obtained from the ONNX community
repositories [Qwen2.5-1.5B-Instruct](https://huggingface.co/onnx-community/Qwen2.5-1.5B-Instruct/tree/d54957e3af1be04546436e874a60fe386041b244)
and [Qwen3-1.7B-ONNX](https://huggingface.co/onnx-community/Qwen3-1.7B-ONNX/tree/3231b522c6e703b2f9b3cd8ea27426a1289a02f2).
Only tokenizer and configuration files (16,169,909 bytes) were downloaded;
the [native replay](public_chat_token_replay.py) pins all eight SHA-256 values.
No model weight, model execution or inference service was used.

Actual Transformers 4.57.1, Tokenizers 0.22.2 and Jinja2 3.1.6:

* All 151,643 base vocabulary mappings and 151,387 ordered merges match
  (the merge JSON representation differs). Seven ordinary invented strings
  encode identically; the two literal thinking-tag controls do not.
* On the **same Qwen3 tokenizer**, substituting only the actual Qwen2.5
  chat template changes 13 of 16 cases. This isolates the template from
  the vocabulary and tokenizer implementation. The 16-case exact repeat
  passes. The old template adds its default system message in user-first
  examples and does not handle the Qwen3 non-thinking generation switch.
* The output count alone is insufficient to prove exact token identity.

For trusted local tokenizer directories, prepare a JSON array of bounded
text-only chat fixtures with unique IDs and explicit booleans. For example:

```json
[{"id":"one","messages":[{"role":"user","content":"Hello"}],
  "add_generation_prompt":true,"enable_thinking":false}]
```

```sh
python -m pip install transformers==4.57.1 tokenizers==0.22.2 jinja2==3.1.6
python -m examples.chat_token_review observe approved-tokenizer cases.json > approved.json
python -m examples.chat_token_review observe delivered-tokenizer cases.json > delivered.json
python -S -m packreceipt chat-token-review approved.json delivered.json --require-approved-sha256 APPROVED_SHA256
```

Use an independently approved digest for APPROVED_SHA256. Review exits
0 for matching case identities, rendered-text digests, token-ID digests
and counts; 1 for differences; 2 for malformed or wrong-pin evidence.
The report does not include prompt text or raw token IDs, but its digests
are not a substitute for protecting private inputs. Observation runs offline,
loads no model and does not enable remote code. The trusted local directory
must be settled. This is a finite fixture receipt, not a proof for every
prompt, tool schema, multimodal format, tokenizer version, or model quality.
The [normalized native observations](public-chat-token-observed.json) are
entirely invented prompts.

The review-only command runs in the development portable zipapp and installed wheel without Transformers. Observation still requires the pinned native tokenizer dependencies in the source environment.
