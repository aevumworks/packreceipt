# Numeric-release gate: equality and inequality cannot both pass

A deployment check often compares a runtime's reported version with an
approved numeric release. A string-like version wrapper can disagree with its
own equality method. The independent receipt implements only a deliberately
narrow numeric-release contract: dotted nonnegative integers with trailing
zero components removed. It compares all six Boolean decisions and identifies
contradictory equality/inequality, with explicit operand representation
(string, tuple, version). It does not implement general PEP 440, prereleases,
local build tags, dependency resolution, or a security policy.

`python -S -B -m packreceipt.version_gate_receipt plan.json actual.json --plan-sha256 SHA`

The plan is a list of `{id,left,right,representation}` objects; actual is a
same-order list of `{id,eq,ne,lt,le,gt,ge}` Boolean decisions. Actual values
must come from the application performing the comparisons. Exit 0 = match,
1 = discrepancy, 2 = invalid/unavailable evidence.

## Source-level native Python evidence

Motivated by [PyTorch #212201](https://github.com/pytorch/pytorch/issues/212201).
The replay executes only the pinned inspected TorchVersion class and its
comparison loop plus the exact two vendored packaging modules from each
source snapshot. It does not install or import the full torch package, run
models or invoke GPU code. Sources:

- PyTorch v2.16.0: 27e20e8715c941909a0fabc8d9efb408936a04b1
- PyTorch main snapshot: 872396bef58672afc9a206c926ebbf09f31b278f

For each, 72 numeric-release comparisons (12 pairs × 3 operand
representations × 2 directions) run six native operators apiece. 34
comparisons have contradictory equality/inequality: 10 strings, 12 tuples,
12 Version objects. All controls using the two vendored Version objects
directly agree with the independent numeric oracle. No provider requests.

Save the three files `torch/torch_version.py`,
`torch/_vendor/packaging/version.py`, `torch/_vendor/packaging/_structures.py`
from one exact snapshot into one directory using those basenames, then run
`python -S -B -m examples.torch_version_gate_replay DIR release` or
`... DIR main`. All three SHA-256 values are checked before executing the
reviewed source; different files are refused. Source-level results are not
a claim about every installed Torch runtime.
