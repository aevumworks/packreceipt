# Review intended executable files after extraction

PackReceipt's byte receipt intentionally excludes permission metadata.
For POSIX source/CLI handoffs, reviewers may independently list the paths
which are supposed to retain the owner execute bit. For example:

```json
["scripts/format","scripts/lint","scripts/test"]
```

From the source checkout, using a quiet extracted folder and a separately
maintained declaration:

```sh
python -m examples.executable_review extracted expected-executables.json
```

Exit 0 means every listed regular file has the owner execute bit; exit 1
means at least one listed file is missing or lacks that bit; exit 2 means
the check was unavailable or invalid. Non-POSIX hosts and linked paths
are unsupported. The result does not establish whether a user can
actually run the file, examine its contents, validate the OS access
policy, measure ACLs, or change any permission. It is not an access-control
audit; use the byte receipt separately. It does not check undeclared files.

## Actual public-source example

At the official [OpenAI Python source revision 3e432ed](https://github.com/openai/openai-python/tree/3e432ed070623e8b2ea7e131d06b297ca0d36b73),
Git records mode 100755 for each of the three named files above. In
a local Linux checkout, Git 2.56.1 created both ZIP and TAR archives
containing only those files; all three ZIP members retained mode 100755.
No upstream script was executed or redistributed.

| Extraction of that trusted local archive | Byte receipt vs TAR | Observed file modes | Declared-bit review |
| --- | --- | --- | --- |
| CPython 3.12.16 zipfile CLI | 3/3 match | 0644 for all three | 3 flags |
| Debian Info-ZIP UnZip 6.00 | 3/3 match | 0755 for all three | 0 flags |
| GNU tar | 3/3 match | 0755 for all three | 0 flags |

This is an extractor-specific observation on one POSIX system, not an
upstream defect or broad claim about Python, ZIP tools, Windows or macOS.
Use the publisher's documented extraction process and compare expected
metadata separately when it matters. No file content changes or
permission repairs are performed by this example.
