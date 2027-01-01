# Review resolved Docker Compose storage before starting a migrated project

Changing the Compose project name or moving its configuration to another
directory can change which named volume or host directory the application will
use, even when both configurations validate and have the same number of mounts.
A self-hosted app may appear to have lost its data because it is pointed at a
different storage endpoint.

This development command compares **two trusted, locally saved resolved
Compose JSON configurations**, not YAML or a running Docker project.

```sh
python -S -B -m packreceipt compose-storage-review approved.json candidate.json --require-approved-sha256 APPROVED_SHA256
```

Use the hash of your independently reviewed original configuration, recorded
before migrating. The Compose CLI's `config --format json` output may contain
environment values: keep it private; do not upload it. The reviewer reads
only the selected files, never evaluates Compose or prints mount paths,
driver options, environment values or other configuration contents. No service
is started. Exit 0 matches selected declarations; 1 mismatch; 2 unavailable.

For an ordinary rendered Linux bind mount, the endpoint is its literal
absolute source path. For a named volume it is the resolved volume name and
optional subpath, not the logical YAML key. Service and container target form
the mount identity. Read-only changes and selected provisioning declarations
(driver, driver options, external and nocopy) are reported separately. Named
volume aliasing to the same effective name is not mistaken for relocation.
Anonymous volumes, unsupported mount types, duplicate target identities and
non-absolute bind paths are unavailable. The code does not resolve symlinks,
check physical volumes, file content, real permissions, other mount options,
runtime compatibility or backup completeness. It is not permission to launch.

## Native evidence

[Docker Compose v5.8.1](https://github.com/docker/compose/releases/tag/v5.8.1)
Linux x86-64 standalone binary, SHA-256
`cf2713394ca63900da5d00e0be12045634cea93a504e1ab2f2ae24eed7f2d359`.
Obtain the official binary independently, then:

```sh
python -S -B -m examples.compose_storage_native_replay /path/to/docker-compose
```

22 actual native configuration calls and 22 actual receipt invocations
across the main and module CLI; 6 match, 14 mismatch, 2 unavailable.
Project rename, bind relocation, changed bind source, volume subpath,
read-only, driver options and changed container target were distinguished.
Fixed volume name and equivalent logical alias controls passed.
An anonymous volume cannot be certified. All files were invented; only
`config` was called with an intentionally absent engine socket. No Docker
daemon, images, credentials or containers were used. These are documented
configuration semantics, not defects in Docker Compose.

Official references: [project and path resolution](https://docs.docker.com/reference/cli/docker/compose/),
[config](https://docs.docker.com/reference/cli/docker/compose/config/),
[volume names](https://docs.docker.com/reference/compose-file/volumes/).
