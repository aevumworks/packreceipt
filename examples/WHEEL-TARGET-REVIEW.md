# Did pip update the target directory or just report success?

Real pip 26.3 installations of [idna 3.9](https://pypi.org/project/idna/3.9/)
and [idna 3.10](https://pypi.org/project/idna/3.10/) into disposable local
directories, offline, no dependency resolution or package imports.
Pinned public wheel artifact hashes are in
[public-target-wheel-pins.json](public-target-wheel-pins.json).

| Target operation | Exit | Approved 3.10 package files | Metadata versions | Receipt |
| --- | ---: | ---: | --- | --- |
| Fresh 3.10 install | 0 | 9/9 | 3.10 | match |
| 3.9, then 3.10 without upgrade | 0 | 5/9 | 3.9 and 3.10 | mismatch |
| 3.9, then 3.10 with --upgrade | 0 | 9/9 | 3.9 and 3.10 | mismatch |

Each pip call reports successful installation. The non-upgrade call warns
that the target package directory exists. In the second case four source/data
files remain from 3.9; in the third the payload is correct but duplicate
distribution metadata remains. This does not imply that normal virtualenv
pip installation is broken, or that idna is defective.

Use an independently pinned universal pure-Python wheel and a trusted,
settled target directory:

```sh
python -S -B -m packreceipt wheel-target-review idna-3.10-py3-none-any.whl ./target --require-approved-sha256 946d195a0d259cbba61165e88e65941f16e9b36ea6ddb97f00452bae8b1287d3
```

Exit 0: all direct wheel payload and metadata files (except rewritten
RECORD) match and exactly the expected same-name .dist-info roster is present.
Exit 1: missing or changed approved files or different same-name roster.
Exit 2: malformed, unsupported, linked or unpinned inputs. This is **not**
a full environment audit: no legacy egg metadata, arbitrary extra payload
inventory, path hooks, dependencies, native wheels, remapping, script
generation, concurrent mutation, or actual package import is covered.
The tool never repairs or deletes a target. For reproducible deployment,
build a new target directory and verify it before selecting it.

Native replay (pip 26.3 and two exact local wheel files):
```sh
python -B -m examples.public_target_wheel_replay ./wheelhouse
```
[Observed three-case receipt](public-target-wheel-observed.json).

## A more severe shared namespace case: Google GenAI disappears

An independently observed failure during isolated SDK setup led to a
controlled experiment with the actual public google-auth 2.63.7 and
google-genai 3.12.0 universal wheels. Both publish files under the
`google/` directory but have distinct payloads. No provider API or
package import was involved in the replay.

With pinned pip 26.3, installing both wheels into one new target passes
both receipts (80 auth payload members and 731 GenAI payload members).
Reinstalling **only** the same google-auth wheel with `--target --upgrade`
returns 0; every one of the 731 approved GenAI payload members is now absent.
Both installed metadata names and versions remain unchanged. Rebuilding
both in a separate new target passes both receipts again.

This is not a Google SDK bug or evidence about normal virtualenv updates.
A target update can replace a shared top-level directory, so verify the
approved full package set, not just the updated wheel.

```sh
python -m pip download --no-deps --only-binary=:all: --dest wheelhouse google-auth==2.63.7 google-genai==3.12.0
python -B -m examples.public_namespace_target_replay wheelhouse
```
The replay independently pins both wheel digests and uses only temporary
directories, without importing installed payload. See
[observed results](public-namespace-target-observed.json).

### Verify the entire approved wheel set in one command

Use the existing [pip plan contract format](PIP-PLAN-REVIEW.md) with
canonical distribution names and exact literal version and wheel SHA-256.
Keep its digest independent of the target update.

```json
{
  "google-auth": {"version":"2.63.7","sha256":"f16b9bebc3ce358cbc1196d2ce052c8aad0742a0ab869ec07f85de586abb6058"},
  "google-genai": {"version":"3.12.0","sha256":"5e4568139b26829212b5925462a3d3d17d76f68958289b44575a9c80fb01103c"}
}
```

```sh
python -S -B -m packreceipt pip-target-review approved.json wheelhouse target --require-contract-sha256 APPROVED_CONTRACT_SHA256
```

The command first requires a matching complete flat wheelhouse. It then
checks every approved direct-purelib universal wheel's payload against
the target, binds internal metadata to the approved identity and checks
the entire target's .dist-info roster. The namespace example now tests
this gate as well: the wheelhouse and metadata roster match even after
the auth-only reinstall, but the complete target receipt rejects it.
An unexpected .dist-info directory also fails. Legacy egg metadata is
unsupported. If the wheelhouse fails the gate, target inspection is
not performed.

This is a read-only finite receipt, not an installer: it does not
establish dependency compatibility, detect arbitrary unapproved extra
payload, or prove what runtime imports. It requires an ordinary settled
target, at most 128 approved wheels, and the existing bounded wheel
reader. Source, dependency-free portable zipapp and installed wheel
use the same command.
