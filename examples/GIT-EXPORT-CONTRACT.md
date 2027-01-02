# Git source archive is not always a raw tree export

A commit's raw blob inventory and its intended archive contract can differ deliberately. Native Git 2.56.1 created a fictional repository with `notes.txt export-ignore` and `version.txt export-subst`. Commit ZIP omits notes and substitutes the full commit ID into version. Tree ZIP omits notes but retains the literal version placeholder. Dirty working-tree attributes are ignored by default; opt-in `--worktree-attributes` instead includes notes and skips version, even while the ZIP comment still claims the same commit ID.

Existing raw-tree review properly rejects all four as raw-blob mismatches. An independently declared transformed package contract accepts commit and dirty-default output, refuses tree and dirty-opt-in output. The Git ZIP comment alone is not evidence of correct payload.

This is actual native Git behavior, not a defect. The example independently constructs the intended files from fictional raw inputs and the pinned commit, rather than using the received package as its own approval. It does not interpret arbitrary export-subst format strings or arbitrary attribute rules, authenticate a commit, or extract untrusted archives.

```sh
python -S -B -m examples.git_export_contract_replay
```

[Recorded observations](git-export-contract-observed.json).
