# Verify an explicitly approved source export

A source ZIP with a commit comment can contain different payloads because export-ignore/export-subst and worktree attributes affect the output. See [the original four-case replay](GIT-EXPORT-CONTRACT.md).

For a trusted local repository, independently approve a JSON plan listing **every regular committed tree path** and one deliberate action, e.g.:

```json
{
  "commit": "EXACT_40_CHARACTER_COMMIT_SHA",
  "actions": {
    ".gitattributes": "copy",
    "readme.txt": "copy",
    "notes.txt": "omit",
    "version.txt": "subst-full-commit"
  }
}
```

The example is illustrative, not a turnkey plan for a different repository. The source commit must actually exist in your local Git object store. Copy preserves raw blob bytes; omit intentionally leaves out a member; subst-full-commit replaces literal `$Format:%H$` with the exact commit hash and rejects other residual `$Format:` directives. No guessing from dirty working-tree attributes. Every file must be classified, omissions are not silently accepted, and only committed regular blobs are supported. Gitlinks and symlinks are refused by the existing raw-tree reader. This is a narrow explicit content contract, not a general Git attribute evaluator or commit-authentication mechanism.

```sh
python -S -B -m examples.git_export_plan_review /local/repo approved-plan.json received.zip --sha256 APPROVED_PLAN_SHA256
```

Optional `--strip-prefix known-root` or `--require-executables` checks the existing archive semantics. Exit 0 accepts precise transformed bytes and paths, 1 mismatch, 2 unavailable/malformed evidence. The plan hash must be independently approved, not generated from the received ZIP. Read-only ZIP inspection, bounded file and archive content; no extraction or external repository access. ZIP comment is not trusted as payload proof.

Actual Git2.56.1 fixture, five native archive CLI comparisons: commit, explicit prefix and dirty-default accepted; tree and explicit dirty-worktree attributes rejected. Four additional controls reject wrong digest, missing or extra plan entries and unsupported substitution. Expected byte hashes independently calculated from the fictional file literals and commit. Run `python -S -B -m examples.test_git_export_plan_review`.
