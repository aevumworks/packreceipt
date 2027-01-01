# Every version constraint must retain its own decision

[Transformers #52540](https://github.com/huggingface/transformers/issues/52540)
reports that repeated operators in a version conjunction can be lost,
and valid spaces after commas can reject the entire expression.
This standalone offline review checks an independently declared
numeric-release conjunction rather than changing a runtime gate.

Actual Transformers 5.27.1 on Python 3.12.16 with packaging 26.4
ran 40 native comparisons: ten pairs, both orders, comma with or
without a following space. The independent numeric oracle agreed
with packaging's SpecifierSet for all 40. The actual native
require_version outcomes include six false acceptances, 20
unexpected parsing errors (eight for satisfied conjunctions), and
14 correct accept/reject decisions. No model, network request,
dependency installation decision or provider API was involved.

```sh
python -S -B -m packreceipt.constraint_gate_receipt --version 3.12.16 --specifiers ">=99.0,>=3.0" --observed pass
```

Every original clause remains in order and has its own Boolean
verdict. Exit 1 means observed outcome disagrees with the independent
review; 0 means agreement (which may include a correct rejection);
without an observation, exit 0 means every clause is satisfied.
Unsupported inputs return exit 2. No package is installed, no
runtime gate is overridden, and no compatibility claim is made for
prereleases, local suffixes, markers, wildcard or compatible-release
operators, dependency graphs or nonnumeric versions. This is a
narrow review tool and not a replacement for packaging or a resolver.

[Actual native observations](transformers-constraint-observed.json).
Optional replay with transformers==5.27.1, packaging==26.4 and
Python 3.12.16:
`HF_HUB_OFFLINE=1 python -m examples.transformers_constraint_replay`.
