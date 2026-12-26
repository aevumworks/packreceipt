# Review names before a Windows delivery

A byte-identical POSIX delivery can still contain names that common
Windows file APIs or shell tools cannot represent as intended. Run this
read-only command in the current source development build on the sender's receipt, before transferring
the folder:

    python -m packreceipt windows-names delivery-receipt.json

After installing the current source, use `packreceipt windows-names`.
The previous standalone source example remains available. The existing
v0.1.0 release is unchanged.

Exit 0 means no findings under this limited policy, 1 means review is
needed, and 2 means an invalid or unreadable receipt. It lists each
offending component's relative prefix once, even if multiple files lie
beneath the same directory. Path names may be confidential.

The rules are a conservative subset of Microsoft's
[Windows naming guidance](https://learn.microsoft.com/en-us/windows/win32/fileio/naming-a-file)
and [filename whitespace guidance](https://learn.microsoft.com/en-us/troubleshoot/windows-client/shell-experience/file-folder-name-whitespace-characters):
ordinary restricted characters/control codes, leading or trailing
ASCII space, trailing period, and legacy device stems including
superscript-digit COM/LPT variants, with or without extensions.
The stem check also conservatively ignores trailing ASCII spaces
before the first extension dot. This is a naming policy, not an
emulation of NTFS, Win32, Explorer, or every extraction tool.

The development source also includes the console device stems
`CONIN$` and `CONOUT$`. Like the BatchReceipt preflight, the stem
check uses uppercase matching and strips ASCII spaces before the
first dot. This follows the conservative [CPython Windows-path rule](https://github.com/python/cpython/blob/3.13/Lib/ntpath.py),
not a claim that every spelling is a device on every Windows version.
For example, the POSIX synthetic delivery of six files including
`CONIN$.txt`, `conout$ .log`, a nested `CONIN$ .dir`, and
`CONıN$.txt` (dotless i) passed byte verification. The earlier
name review found none; the corrected component review finds four
offending prefixes. The two ordinary controls remain unflagged.
No reserved device was opened on Windows.

## Observed replay

In a Linux temporary folder, 16 distinct synthetic files with different
contents were created and scanned. Exact re-verification passed,
and the existing Unicode alias review reported zero collision groups.
The new policy identified eight unique path prefixes needing review:

| Category | Examples from synthetic receipt |
| --- | --- |
| Legacy device stem | NUL.txt, LPT9.tar.gz, Com¹ (directory) |
| Boundary character | leading ASCII space; trailing period |
| Restricted character | nested colon, question mark, embedded tab |

The other paths included Chinese names, internal spaces, a leading dot,
COM10.txt and NULled.txt. No target Windows filesystem was used. The
manifest-only tests do not attempt to create reserved names on Windows.

The policy does not check maximum path length, filesystem-specific
short names, path aliases, empty directories, all Unicode whitespace
restrictions, or actual write/extraction success. Use the existing
Unicode alias review separately and verify the actual received folder
with PackReceipt. No names are changed and nothing is uploaded.
