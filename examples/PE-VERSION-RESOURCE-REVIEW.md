# Check a Windows executable's declared version resource, without executing it

[uv #24249](https://github.com/astral-sh/uv/issues/24249) requests
Windows executable version metadata for package inventory. We independently
inspected the three executable members in each official PyPI Windows
x64 wheel ([0.13.15](https://pypi.org/project/uv/0.13.15/),
[0.14.0](https://pypi.org/project/uv/0.14.0/)). The wheel SHA-256 matched
the corresponding PyPI digest. All six members lacked resource type 16
(VERSIONINFO); GNU objdump and pefile agreed independently. We did not
install the wheels, run their binaries, or test Windows-generated
third-party entry point launchers.

The official [CPython 3.12.10 embedding distribution](https://www.python.org/downloads/release/python-31210/)
was downloaded twice with identical observed SHA-256. Both python.exe
and pythonw.exe contain a version resource. The declared fixed file
version is [3,12,10150,1013]; their ProductVersion strings are 3.12.10.
These are different declarations and neither should be transformed
into the other by guessing. A missing resource is not proof of version
zero or of the installed package's identity.

## Read a trusted pinned executable

Install the optional pefile dependency, not the target executable.
Pin the approved binary bytes separately. Run from the repository root:

    python -B -m examples.pe_version_review trusted.exe --approved-sha256 EXPECTED_SHA256 --expected-product-name Python --expected-product-version 3.12.10

Without expected product strings, the check requires a present, readable
fixed version resource. Exit 0 means the selected declarations match;
1 means missing resource or differing expected strings; 2 means
unavailable (including invalid or unpinned bytes, absent dependency).
Fixed numeric file/product version tuples and string tables remain
separate. To require a specific fixed file-version tuple as well, use
--expected-fixed-file-version 3.12.10150.1013 for the Python fixture.
The option accepts four decimal unsigned 16-bit components and compares
all parsed fixed file-version records. It does not infer a tuple from
a package version string. All available string tables must match explicitly supplied
expectations. This is a limited read-only declaration check of trusted
producer artifacts, at most 64 MiB per executable. It does not verify
Authenticode, malware safety, SBOM completeness, executable behavior,
or product identity. Neither parsing nor the archive receipt executes
the selected program.

Offline native evidence review:

    python -S -B -m unittest tests.test_pe_version_resource_replay

Native replay with local pinned archives, pefile 2024.8.26 and objdump:

    python -B -m examples.pe_version_resource_replay DIRECTORY

No target binaries are executed. The three archive names and pins are
explicit in the replay script.
