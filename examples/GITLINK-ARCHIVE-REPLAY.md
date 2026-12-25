# A source archive can contain a submodule directory but not its source

A Git superproject records a child commit as a gitlink (tree mode
160000); that entry is not a regular tracked directory of the child
repository's files. A source archive from the superproject may
therefore leave the expected directory present, but the child content
absent.

The reproducible offline test constructs two fictional repositories
locally. The child has exactly one `settings.txt` at the pinned commit
and a second revision with a different same-size payload. The parent
tracks `README.md`, `.gitmodules`, and the gitlink
`vendor/module` at the first child commit. No clone, network request,
checkout of a third-party submodule, or user repository is needed.

The real `git archive HEAD` of the parent contains README,
.gitmodules and the vendor/module directory, but no settings.txt.
The test explicitly combines the parent's archive with the **pinned**
child's archive to make the approved folder, then independently
checks both the incomplete archive and an archive assembled with the
wrong child revision.

Observed on Git 2.56.1 and CPython 3.12.16:

| Folder | Required directory present? | File acceptance | Diagnosis |
| --- | --- | --- | --- |
| Parent archive only | Yes | Exit 1 | Missing vendor/module/settings.txt |
| Parent plus wrong child revision | Yes | Exit 1 | Modified vendor/module/settings.txt, same total bytes |
| Parent plus pinned child revision | Yes | Exit 0 | All 3 expected files unchanged |

The archive itself is not defective, and the directory-only review
answers its declared directory question correctly. A valid archive or
present directory does not establish that the intended child files
were delivered. A manifest must be prepared from the **complete
approved package**, not from the incomplete received archive.

```sh
python -m packreceipt scan ./approved-complete --out ./expected.json
python -m packreceipt verify ./expected.json ./received --html ./review.html
```

Reproduce the actual Git archive and CLI checks from the source root:

```sh
python -m unittest discover -s tests -p test_gitlink_archive_replay.py -v
```

The demonstration uses only predeclared synthetic members and does
not fetch submodules or extract untrusted archives. PackReceipt
compares declared paths and bytes; it does not resolve gitlinks,
authenticate Git commits, identify the intended child revision on its
own, or establish that a packaged project actually builds.
