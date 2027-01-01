# Review local Git dependency object format and revision

Git repositories can use SHA-1 or SHA-256 object IDs. A successful clone by
Git itself does not prove that a dependency manager can lock the same source.

[uv #16007](https://github.com/astral-sh/uv/issues/16007) reports an
object-format mismatch. In actual uv 0.13.15 and 0.14.0, local repositories
with identical invented package metadata were locked at HEAD or an explicit
full commit ID. All four SHA-1 locks matched their independent source plans;
all four SHA-256 operations failed with an algorithm mismatch and no lock.
Native Git clone and revision checks passed for both formats. No package
was built or executed and no repository was fetched from the network.

For a local repository you own, obtain the independently approved object
format and full commit using `git rev-parse --show-object-format` and
`git rev-parse HEAD`. Record the exact file URI (including a query string
for an explicitly requested revision) and expected commit, for example:

```json
{"local-package":{"locator":"file:///approved/local-package","object_format":"sha256","revision":"<64 lowercase hexadecimal characters>"}}
```

Then verify the delivered uv lock with Python 3.11+:

```sh
python -S -B examples/git_object_lock_review.py approved.json uv.lock --plan-sha256 APPROVED_PLAN_SHA256
```

The receipt compares the whole Git-source roster and exact locator/commit
strings against the pinned plan. Non-Git packages are outside this contract.
Missing lock evidence returns exit 2, mismatch exit 1, acceptance exit 0.
The SHA-256 format is supported by the reader even when the particular uv
version cannot produce such a lock; the SHA-256 success fixture in the unit
tests is a synthetic format control, not a uv-generated lock. The tool
does not repair, fetch, install, build, or infer Git provenance from an ID.

Reproduce using `python examples/git_object_lock_native.py /path/to/uv`
with Git 2.29+ supporting SHA-256, Python 3.11+ and the two pinned uv versions.

## No-install example

The included plan and lock were captured from the actual local SHA-1
fixture. Its synthetic file URI is a literal identity; the repository
need not exist to check the receipt:

```sh
python -S -B examples/git_object_lock_review.py examples/git-object-lock-demo/approved.json examples/git-object-lock-demo/native.uv.lock --plan-sha256 2471f82965f098ec15c2c06323a61b018ed573161eb9a0fb5f9131a96216b776
```
