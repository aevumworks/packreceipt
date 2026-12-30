# Go example package discovery

A project can ship every file and still provide an invalid entry command
when examples have a separate Go module. This is a functional source
package check, not a security or compilation claim.

The existing [OpenAI Go issue #1465](https://github.com/openai/openai-go/issues/1465)
identified a mismatch in the pinned [CONTRIBUTING.md](https://github.com/openai/openai-go/blob/3300ba5d054f6dab3fd856746756fb85c34a3e77/CONTRIBUTING.md)
at revision `3300ba5d054f6dab3fd856746756fb85c34a3e77`. The root module
is `github.com/openai/openai-go/v4`, while examples have a separate
`github.com/openai/openai-go/examples` module. The issue explicitly
states the reporter did not execute a compiler.

## Native verification

Go 1.26.0 linux/amd64 (official archive SHA-256
`aac1b08a0fb0c4e0a7c1555beb7b59180b05dfc5a3d62e40e9de90cd42f88235`).
All 16 runnable, immediate example folders in the actual GitHub source
were examined. Native package lookup from the root failed 16/16 with
“main module ... does not contain package”; package lookup from each
example directory succeeded 16/16 and returned the exact example module
and package name. No Go example was compiled or executed, no API was
contacted, and no module dependencies were available or fetched. A
tarball extraction needs `-buildvcs=false` for this lookup.

```sh
# From a trusted checkout of the pinned openai-go source above:
GOWORK=off GOPROXY=off GOTOOLCHAIN=local go list -find -buildvcs=false ./examples/audio-transcriptions
GOWORK=off GOPROXY=off GOTOOLCHAIN=local go -C examples/audio-transcriptions list -find -buildvcs=false .
```

Use the package entry from its own examples module when following the
SDK documentation. The `go list -find` result does not prove the
example can compile or run; those require dependencies, environment and
appropriate credentials. The [SDK contributor instructions](https://github.com/openai/openai-go/blob/3300ba5d054f6dab3fd856746756fb85c34a3e77/AGENTS.md)
already describe `go run .` from the example's directory. This replay
does not run that command.

```sh
# From PackReceipt:
python -S -B -m examples.go_module_entry_replay /path/to/pinned/openai-go --go /path/to/go
```

The trusted checkout is read-only for this experiment; temporary caches,
explicit offline module settings and disabled VCS stamping isolate the
package lookup. This is not a sandbox or general Go resolver. No duplicate
upstream issue or PR has been submitted.

[Recorded native result](go-module-entry-observed.json).
