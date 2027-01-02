# Build a new source ZIP without depending on mutable Git export attributes

The explicit [export plan receiver](GIT-EXPORT-PLAN-REVIEW.md) checks approved copy / omit / literal full-commit substitution against pinned ordinary blobs. This companion builds a new ZIP directly from those same immutable Git objects, with explicit UNIX modes, fixed timestamp, sorted names and ZIP_STORED (no compression-version dependence). It reads the result back using the independent ZIP manifest verifier and exact mode check, then exclusively creates a new destination. It does not run Git archive or consult working-directory/info attributes.

Native Git2.56.1 qualification: a local fictional repo initially has a matching git archive. Adding .git/info/attributes (without changing commit or invoking --worktree-attributes) causes ordinary git archive to include an unintended text file and omit intended version.txt. The archive comment still carries the same commit. The explicit staged builder yields identical ZIP bytes before/after this local attribute change, matching approved content/modes. Seven actual native/staged comparisons (three new explicit ZIPs, two native exports, two refusal paths); existing output and Git source remain unchanged.

```sh
python -S -B -m examples.git_export_stage /local/repo approved-plan.json new.zip --sha256 APPROVED_PLAN_SHA256
python -S -B -m examples.git_export_plan_review /local/repo approved-plan.json new.zip --sha256 APPROVED_PLAN_SHA256 --require-executables
```

Optional --prefix ROOT for build and corresponding --strip-prefix ROOT for review. Approve every committed ordinary path first (see plan format in linked receiver). Literal $Format:%H$ substitution only. No symlink, gitlink, arbitrary export attribute parser, source authenticity, build/install guarantees, or exact byte identity with a native git archive are claimed. Trusted stable repo and output directory; supported hard links required. Exit 0 accepted, 2 refused. It never overwrites existing output or runs code from the repository, and does not publish a GitHub release. ZIP metadata itself is not an authentication mechanism. The source package uses an independent explicit member roster, not producer success alone.

Reproduce with `python -S -B -m examples.test_git_export_stage`.
