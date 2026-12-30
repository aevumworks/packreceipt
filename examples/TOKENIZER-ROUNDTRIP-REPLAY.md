# Identical tokenizer JSON is not an encoding receipt

[Tokenizers #2935](https://github.com/huggingface/tokenizers/issues/2935)
reports a Rust round-trip problem on a real model tokenizer. This is a
separate synthetic Python-binding experiment, not a reproduction of that
particular model or later-ID shift. No model files or weights are used.

A tiny WordLevel tokenizer has two distinct added tokens which can
normalize to the same text, plus a later token and a model-vocabulary
control. Five normalization profiles (lowercase, NFKC, NFC,
accent stripping, and a distinct-token control), two declaration orders,
and three normalized-flag combinations yield 30 configurations, six
actual encoding probes each. We compare the complete ordered ID lists
before and after serializing/loading the tokenizer.

Actual Tokenizers 0.23.2 and 1.0.1, twelve fresh Python processes per
version (2,160 probes each). In the local sample, 0.23.2 changed between
12 and 24 probes per process (204 in total); the 1.0.1 Python binding
changed none. The newer binding is explicitly compiled before encoding.
The JSON object and declaration count stayed identical within each
round trip; all later-token and noncolliding controls stayed stable.
The older collision outcome varies across process runs, so the captured
examples are evidence, not an expected identical failure count in CI.

The raw ID correspondence, not just token strings or JSON equality,
matters to downstream embedding lookup. This experiment does not
establish that 1.0.1 fixes the published Rust issue, or that every
tokenizer/encoding path is safe. Compare an independently approved
probe roster and ordered token IDs before shipping a changed tokenizer.

```sh
python -S -B -m unittest tests.test_tokenizer_roundtrip
python -B -m examples.tokenizer_roundtrip_replay
python -B -m examples.tokenizer_roundtrip_replay --repeat
```

First command is dependency-free; the native replay requires the
selected Tokenizers package. The independent helper compares uint32
nested ID sequences without loading a tokenizer or executing a model,
and rejects a mismatched probe roster length. The fixture is bounded
and uses only invented text.
