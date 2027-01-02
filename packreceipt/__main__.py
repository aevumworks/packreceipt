"""python -m packreceipt (also used by the portable zipapp)."""

import argparse
import contextlib
import hashlib
import io
import json
import os
import shutil
from pathlib import Path
import sys
import tempfile
import textwrap

from . import __version__
from .core import ReceiptError, compare, load_manifest, scan
from .report import iter_render
from .portability import portability, windows_names


def print_status(message: str, *, file=None) -> None:
    """Keep human-readable status writable without changing artifact bytes."""
    stream = sys.stdout if file is None else file
    encoding = getattr(stream, "encoding", None)
    if encoding:
        # Only characters unavailable in this output encoding are escaped.
        message = message.encode(encoding, errors="backslashreplace").decode(encoding)
    print(message, file=stream)


def require_one_link(info: os.stat_result) -> None:
    if info.st_nlink != 1:
        raise ReceiptError("An existing output must have exactly one hard link. Choose a new output path.")


def _write_output(path: Path, emit, force: bool) -> None:
    # Exclusive create for new files. Check the opened file before any
    # truncation when replacing a stable existing output.
    if force:
        try:
            stream = path.open("r+b")
        except FileNotFoundError:
            pass
        else:
            with stream:
                require_one_link(os.fstat(stream.fileno()))
                stream.truncate(0)
                emit(stream)
            return
    with path.open("xb") as stream:
        emit(stream)


def write_bytes(path: Path, content: bytes, force: bool) -> None:
    _write_output(path, lambda stream: stream.write(content), force)


def check_outputs(paths: list[Path], inputs: list[Path], root: Path | None, force: bool) -> None:
    resolved = [path.resolve() for path in paths]
    if len(set(resolved)) != len(resolved):
        raise ReceiptError("Output paths must be different.")
    for path, target in zip(paths, resolved):
        if target in {item.resolve() for item in inputs}:
            raise ReceiptError("An output must not replace an input manifest.")
        if root is not None and target.is_relative_to(root.resolve()):
            raise ReceiptError("Save outputs outside the scanned folder.")
        if path.is_symlink() or (path.exists() and not path.is_file()):
            raise ReceiptError("An output must be a regular file path.")
        if path.exists():
            if not force:
                raise ReceiptError(f"Output exists: {path}. Choose a new path or use --force.")
            require_one_link(path.stat())
        if not path.parent.is_dir():
            raise ReceiptError(f"Output parent directory does not exist: {path.parent}")


def demo() -> int:
    """Exercise the real scan/verify CLI on invented files only."""
    with tempfile.TemporaryDirectory(prefix="packreceipt-demo-") as temp:
        base = Path(temp).resolve()
        sender = base / "sender"
        receiver = base / "receiver"
        sender.mkdir()
        receiver.mkdir()
        files = {"report.txt": b"revision 1", "assets/theme.css": b"body{color:red}"}
        for folder in (sender, receiver):
            for name, content in files.items():
                path = folder / name
                path.parent.mkdir(exist_ok=True)
                path.write_bytes(content)
        manifest = base / "receipt.json"

        def run(args):
            with contextlib.redirect_stdout(io.StringIO()):
                return main(args)

        if run(["scan", str(sender), "--out", str(manifest)]) != 0:
            return 2
        pin = hashlib.sha256(manifest.read_bytes()).hexdigest()
        cases = []

        def verify(name, expected_exit, expected_counts):
            report = base / (name + ".json")
            html = base / (name + ".html")
            code = run(["verify", str(manifest), str(receiver),
                        "--require-manifest-sha256", pin,
                        "--html", str(html), "--json", str(report)])
            counts = (json.loads(report.read_text(encoding="utf-8"))["counts"]
                      if report.is_file() else None)
            cases.append({"case": name, "exit": code, "counts": counts,
                          "ok": code == expected_exit and counts == expected_counts
                          and html.is_file()})

        def expected(modified=0, removed=0, unchanged=2):
            return {"modified": modified, "moved": 0, "added": 0,
                    "removed": removed, "unchanged": unchanged}

        verify("complete", 0, expected())
        (receiver / "report.txt").write_bytes(b"revision 2")
        verify("same_size_wrong_revision", 1, expected(modified=1, unchanged=1))
        (receiver / "assets/theme.css").unlink()
        verify("missing_and_modified", 1, expected(modified=1, removed=1, unchanged=0))
        unchanged = all((sender / name).read_bytes() == content
                        for name, content in files.items())
        demo_ok = all(case["ok"] for case in cases) and unchanged
        print(json.dumps({"demo_ok": demo_ok, "sender_unchanged": unchanged,
                          "cases": cases}, indent=2))
        return 0 if demo_ok else 1


def help_width() -> int:
    return max(24, min(88, shutil.get_terminal_size().columns - 2))


def command_guide(entries: dict[str, str], *, width: int | None = None) -> str:
    """Group the actual registered commands without duplicating their names."""
    groups = {
        "Folder deliveries": [],
        "Python packages and environments": [],
        "Node and npm": [],
        "Model files and tokenizers": [],
        "Container images": [],
        "Other artifact checks": [],
    }
    for name, description in entries.items():
        if name in {"demo", "scan", "verify", "compare", "portability", "windows-names", "literal-name-review"}:
            group = "Folder deliveries"
        elif name.startswith(("wheel-", "pip-", "uv-", "import-")) or name == "pip-lock":
            group = "Python packages and environments"
        elif name.startswith(("node-", "npm-")):
            group = "Node and npm"
        elif name.startswith(("gguf-", "safetensors-", "model-input-", "tokenizer-", "padded-", "overflow-", "chat-", "generation-")):
            group = "Model files and tokenizers"
        elif name.startswith("oci-"):
            group = "Container images"
        else:
            group = "Other artifact checks"
        groups[group].append((name, description))
    # Match argparse's terminal margin, with a readable cap for wide displays.
    width = help_width() if width is None else max(24, min(88, width))
    lines = textwrap.wrap("First run (invented files, no installation):", width=width)
    # Keep example commands intact so they remain directly copyable.
    lines.extend(("  python -m packreceipt demo", "For a command's arguments:",
                  "  python -m packreceipt COMMAND --help"))
    for group, choices in groups.items():
        if not choices:
            continue
        lines.extend(("", group + ":"))
        for name, description in choices:
            lines.extend(textwrap.wrap(name + "  " + description, width=width,
                                      initial_indent="  ", subsequent_indent="    ",
                                      break_long_words=False, break_on_hyphens=False))
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=textwrap.fill(
        "Local delivery-folder receipts and readable comparison reports.", width=help_width()),
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--version", action="version", version=f"PackReceipt {__version__}")
    sub = parser.add_subparsers(dest="command", required=True, metavar="COMMAND")
    entries: dict[str, str] = {}
    def add_command(name: str, *, help: str):
        entries[name] = help
        return sub.add_parser(name, description=help)

    add_command("demo", help="Run a self-contained delivery experiment without user files.")
    literal_names=add_command("literal-name-review",help="Compare literal prefix/suffix filenames and their file contents.")
    literal_names.add_argument("source",type=Path)
    literal_names.add_argument("delivered",type=Path)
    literal_names.add_argument("--rule",action="append",default=[],help="literal prefix=VALUE or suffix=VALUE; repeat in order")
    from .wheel_plugin_review import add_arguments as add_plugin_arguments
    add_plugin_arguments(add_command("wheel-plugin-review",help="Check exact entry-point group ownership across pinned wheels."))
    from .wheel_command_review import add_arguments as add_command_arguments
    add_command_arguments(add_command("wheel-command-review",help="Check one explicit launcher declaration in a pinned wheel."))
    wheel_parser = add_command("wheel-review", help="Verify a local wheel without installing or executing it.")
    wheel_parser.add_argument("wheel", type=Path)
    wheel_parser.add_argument("--require-universal", action="store_true", help="require exact py3-none-any and purelib true")
    wheel_parser.add_argument("--require-coinstalled-libs", action="store_true", help="reject exact library destination collisions when purelib and platlib share a directory")
    wheel_parser.add_argument("--require-elf64-machine", choices=("x86_64","aarch64"), help="check selected Linux ELF64 little-endian machine headers")
    wheel_parser.add_argument("--require-windows-launcher-unique",action="store_true",help="pip 26.3 generated Windows launcher namespace; no raw scripts")
    wheel_parser.add_argument("--require-posix-script-case-unique",action="store_true",help="explicit case-insensitive ASCII POSIX script namespace check")
    wheel_parser.add_argument("--console-contract", type=Path, help="independently approved JSON console-script bindings")
    wheel_parser.add_argument("--dependency-contract", type=Path, help="independently approved exact dependency declarations")
    wheel_parser.add_argument("--require-dependency-contract-sha256", help="independently approved exact dependency contract bytes")
    wheel_resources = add_command("wheel-resource-review", help="Compare required data files in a trusted local wheel against a pinned contract.")
    wheel_resources.add_argument("wheel", type=Path)
    wheel_resources.add_argument("contract", type=Path)
    wheel_resources.add_argument("--require-contract-sha256", required=True)
    wheel_set=add_command("wheel-set-review",help="Review explicitly selected wheels for exact shared library destinations; assumes coinstalled purelib and platlib.")
    wheel_set.add_argument("wheels",nargs="+",type=Path)
    wheel_set.add_argument("--max-member-mib",type=int,default=32,choices=range(32,129),metavar="[32-128]",help="explicitly raise per-member expanded budget; combined 128 MiB limit remains")
    dependency_parser=add_command("wheel-dependency-contract",help="Compile a new literal dependency contract from a pinned approved wheel.")
    dependency_parser.add_argument("approved",type=Path)
    dependency_parser.add_argument("--require-approved-sha256",required=True)
    dependency_parser.add_argument("--out",type=Path,required=True)
    pip_origin=add_command("pip-origin-review",help="Compare a selected installed distribution's local direct-origin declaration.")
    pip_origin.add_argument("contract",type=Path)
    pip_origin.add_argument("dist_info",type=Path)
    pip_origin.add_argument("--require-contract-sha256",required=True)
    pip_intent=add_command("pip-intent-review",help="Compare a pip report wheel roster and explicit requested roots/extras.")
    pip_intent.add_argument("contract",type=Path)
    pip_intent.add_argument("report",type=Path)
    pip_intent.add_argument("--require-contract-sha256",required=True)
    pip_intent_lock=add_command("pip-intent-lock",help="Compile independently approved roots and transitive hash constraints.")
    pip_intent_lock.add_argument("contract",type=Path)
    pip_intent_lock.add_argument("--out-dir",type=Path,required=True)
    pip_intent_lock.add_argument("--require-contract-sha256",required=True)
    pip_plan=add_command("pip-plan-review",help="Compare admitted pip dry-run report wheel identities with an independent contract.")
    pip_plan.add_argument("contract",type=Path)
    pip_plan.add_argument("report",type=Path)
    pip_plan.add_argument("--require-contract-sha256")
    pip_plan.add_argument("--wheelhouse",type=Path,help="also verify actual quiet flat wheelhouse contents")
    pip_plan.add_argument("--require-coinstalled-libs",action="store_true",help="also require exact shared library projection of approved selected wheels")
    pip_plan.add_argument("--max-member-mib",type=int,default=32,choices=range(32,129),metavar="[32-128]",help="explicit member budget for library projection")
    import_contract=add_command("wheel-import-contract",help="Compile a source-import contract from one independently pinned purelib wheel.")
    import_contract.add_argument("wheel",type=Path)
    import_contract.add_argument("--require-approved-sha256",required=True)
    import_contract.add_argument("--module",required=True)
    import_contract.add_argument("--root-index",required=True,type=int)
    import_contract.add_argument("--out",required=True,type=Path)
    origin=add_command("import-origin-review",help="Review explicit ordered roots for a pinned top-level source-module binding, without importing it.")
    origin.add_argument("contract",type=Path)
    origin.add_argument("--require-contract-sha256",required=True)
    origin.add_argument("--root",type=Path,action="append",required=True)
    matrix=add_command("pip-plan-matrix-review",help="Check every approved plan case against one exact wheel roster.")
    matrix.add_argument("contract",type=Path)
    matrix.add_argument("--require-contract-sha256",required=True)
    matrix.add_argument("--report",nargs=2,action="append",default=[],metavar=("CASE","PATH"))
    uv_lock=add_command("uv-lock-review",help="Compare a restricted exact uv compile lock with independently approved wheel identities.")
    uv_lock.add_argument("contract",type=Path)
    uv_lock.add_argument("lock",type=Path)
    uv_lock.add_argument("--require-contract-sha256",required=True)
    uv_runtime=add_command("uv-runtime-review",help="Compare approved import owners against saved uv preview workspace metadata.")
    uv_runtime.add_argument("approved",type=Path)
    uv_runtime.add_argument("metadata",type=Path)
    uv_runtime.add_argument("--require-contract-sha256",required=True)
    python_manifest=add_command("python-build-manifest",help="Bind an approved Python build URL to a pinned release checksum list.")
    python_manifest.add_argument("selection",type=Path)
    python_manifest.add_argument("manifest",type=Path)
    python_manifest.add_argument("--manifest-tag",required=True)
    python_manifest.add_argument("--require-manifest-sha256",required=True)
    python_manifest.add_argument("--require-selection-sha256",required=True)
    python_manifest.add_argument("--archive",type=Path)
    uv_candidate=add_command("uv-python-candidate",help="Select an explicit stable Python candidate from an approved offline uv catalog.")
    uv_candidate.add_argument("catalog",type=Path)
    uv_candidate.add_argument("policy",type=Path)
    uv_candidate.add_argument("--require-catalog-sha256",required=True)
    uv_candidate.add_argument("--expect-key")
    uv_candidate.add_argument("--expect-url")
    uv_suffix=add_command("uv-version-suffix-review",help="Preflight a pinned roster of supported numeric-suffix versions against the observed uv limit.")
    uv_suffix.add_argument("contract",type=Path)
    uv_suffix.add_argument("--require-contract-sha256",required=True)
    tokenizer_roundtrip=add_command("tokenizer-roundtrip-review",help="Compare pinned ordered tokenizer probe IDs without loading a tokenizer.")
    tokenizer_roundtrip.add_argument("approved",type=Path)
    tokenizer_roundtrip.add_argument("candidate",type=Path)
    tokenizer_roundtrip.add_argument("--require-approved-sha256",required=True)
    tokenizer_capability=add_command("tokenizer-capability-review",help="Check required source spans and complete unique-ID token windows against a pinned plan.")
    tokenizer_capability.add_argument("approved",type=Path)
    tokenizer_capability.add_argument("candidate",type=Path)
    tokenizer_capability.add_argument("--require-approved-sha256",required=True)
    lock_parser=add_command("pip-lock",help="Create a new conventional hash-pinned pip requirements file from an approved contract.")
    lock_parser.add_argument("contract",type=Path)
    lock_parser.add_argument("--require-contract-sha256",required=True)
    lock_parser.add_argument("--out",type=Path,required=True)
    local_capture=add_command("pip-local-source-contract",help="Pin source trees for an unconditional local pylock (Python 3.11+).")
    local_capture.add_argument("root",type=Path)
    local_capture.add_argument("lock",type=Path)
    local_capture.add_argument("--require-lock-sha256",required=True)
    local_capture.add_argument("--out",type=Path,required=True)
    local_review=add_command("pip-local-source-review",help="Compare local pylock source files to a pinned approval (Python 3.11+).")
    local_review.add_argument("root",type=Path)
    local_review.add_argument("lock",type=Path)
    local_review.add_argument("contract",type=Path)
    local_review.add_argument("--require-contract-sha256",required=True)
    local_rebase=add_command("pip-local-lock-rebase",help="Create a new local-only pylock at an approved workspace location (Python 3.11+).")
    local_rebase.add_argument("root",type=Path)
    local_rebase.add_argument("source",type=Path)
    local_rebase.add_argument("destination",type=Path)
    local_rebase.add_argument("--require-lock-sha256",required=True)
    node_origin=add_command("node-import-review",help="Verify pinned installed Node module origin without executing it (Node 24).")
    node_origin.add_argument("root",type=Path)
    node_origin.add_argument("contract",type=Path)
    node_origin.add_argument("--require-contract-sha256",required=True)
    npm_parser = add_command("npm-export-review",help="Verify explicit Node 24 and opt-in browser npm export bindings.")
    npm_parser.add_argument("archive",type=Path)
    npm_parser.add_argument("contract",type=Path)
    npm_parser.add_argument("--require-contract-sha256",help="independently approved exact contract bytes")
    bin_parser = add_command("npm-bin-review",help="Verify an approved installed npm POSIX bin link or explicit Windows CMD shim without executing it.")
    bin_parser.add_argument("root",type=Path)
    bin_parser.add_argument("contract",type=Path)
    bin_parser.add_argument("--require-contract-sha256",required=True)
    bin_parser.add_argument("--windows-cmd-shim",action="store_true",help="Verify only pinned plain Node cmd-shim 8.0.0 .cmd template.")
    bin_lock_parser = add_command("npm-bin-lock-review",help="Find potential root bin collisions from a pinned npm v3 lockfile.")
    bin_lock_parser.add_argument("lock",type=Path)
    bin_lock_parser.add_argument("--require-lock-sha256",required=True)
    fk_parser = add_command("sqlite-fk-review",help="Check a settled SQLite database against an approved FK inventory.")
    fk_parser.add_argument("database",type=Path)
    fk_parser.add_argument("contract",type=Path)
    fk_parser.add_argument("--require-contract-sha256",help="independently approved exact contract bytes")
    triangle_parser = add_command("gltf-triangle-review", help="Verify exact ordered GLB local triangle positions.")
    triangle_parser.add_argument("approved",type=Path)
    triangle_parser.add_argument("received",type=Path)
    triangle_parser.add_argument("--require-approved-sha256",help="independently approved GLB byte hash")
    triangle_parser.add_argument("--default-morph-pose",action="store_true",help="opt in to bounded default local morph-position receipt")
    gguf_parser = add_command("gguf-header-review",help="Review a local GGUF v3 header and declared tensor extents.")
    from .gguf_header_review import add_arguments as add_gguf_arguments
    add_gguf_arguments(gguf_parser)
    from .gguf_shard_review import add_arguments as add_shards_arguments
    add_shards_arguments(add_command("gguf-shard-review",help="Review numbered GGUF shards and optional approved hashes."))
    from .model_input_review import add_arguments as model_input_args
    model_input_args(add_command("model-input-review",help="Check pinned local shard ownership and saved runtime evidence together."))
    from .compose_storage_review import add_arguments as compose_storage_args
    compose_storage_args(add_command("compose-storage-review",help="Compare pinned saved Compose storage declarations."))
    st_index=add_command("safetensors-index-review",help="Verify exact tensor-to-shard ownership from local headers and a pinned index.")
    st_index.add_argument("index",type=Path)
    st_index.add_argument("--shard",type=Path,action="append",required=True)
    st_index.add_argument("--require-index-sha256",required=True)
    from .generation_stop_review import add_arguments as add_stop_arguments
    add_stop_arguments(add_command("generation-stop-review",help="Compare explicitly pinned EOS token declarations."))
    from .oci_platform_review import add_arguments as add_oci_arguments
    add_oci_arguments(add_command("oci-platform-review",help="Review pinned OCI index and config platform metadata."))
    from .oci_layer_review import add_arguments as add_oci_layer_arguments
    add_oci_layer_arguments(add_command("oci-layer-review",help="Verify pinned transport-layer digests and ordered DiffIDs."))
    from .oci_path_projection import add_arguments as add_oci_path_arguments
    add_oci_path_arguments(add_command("oci-path-review",help="Verify a selected ordinary path through ordered TAR layers."))
    from .oci_layout_delivery import add_arguments as add_oci_delivery_arguments
    add_oci_delivery_arguments(add_command("oci-layout-delivery-review",help="Review explicitly scoped OCI layout copy completeness."))
    from .padded_token_review import add_capture_arguments as add_capture_pad_arguments
    add_capture_pad_arguments(add_command("padded-token-capture",help="Summarize an explicit local batch of token IDs and masks."))
    from .padded_token_review import add_review_arguments as add_pad_arguments
    add_pad_arguments(add_command("padded-token-review",help="Compare pinned padded token and attention-mask receipts."))
    from .overflow_window_review import add_arguments as add_overflow_arguments
    add_overflow_arguments(add_command("overflow-window-review",help="Compare pinned overflow token row ownership and offsets."))
    from .chat_token_review import add_review_arguments as add_chat_arguments
    add_chat_arguments(add_command("chat-token-review",help="Compare pinned chat prompt token receipts without a tokenizer."))
    from .wheel_target_review import add_arguments as add_target_arguments
    add_target_arguments(add_command("wheel-target-review",help="Verify pinned direct wheel bytes and installed distribution metadata roster."))
    from .pip_target_review import add_arguments as add_pip_target_arguments
    add_pip_target_arguments(add_command("pip-target-review",help="Review complete pinned wheel set and installed direct payload/metadata."))
    scan_parser = add_command("scan", help="Hash a folder into a SHA-256 manifest.")
    scan_parser.add_argument("folder", type=Path)
    scan_parser.add_argument("--out", required=True, type=Path)
    scan_parser.add_argument("--label", help="Public folder label (defaults to folder name).")
    scan_parser.add_argument("--force", action="store_true")
    portability_parser = add_command("portability", help="Review conservative Unicode case and normalization collisions in a manifest.")
    portability_parser.add_argument("manifest", type=Path)
    names_parser = add_command("windows-names", help="Review common Windows filename restrictions in a manifest.")
    names_parser.add_argument("manifest", type=Path)
    compare_parser = add_command("compare", help="Compare two saved manifests.")
    compare_parser.add_argument("before", type=Path)
    compare_parser.add_argument("after", type=Path)
    verify_parser = add_command("verify", help="Hash a received folder and compare with a saved receipt.")
    verify_parser.add_argument("manifest", type=Path)
    verify_parser.add_argument("folder", type=Path)
    verify_parser.add_argument("--require-manifest-sha256",
                               help="require the independently approved exact manifest bytes before scanning")
    for command in (compare_parser, verify_parser):
        command.add_argument("--html", required=True, type=Path)
        command.add_argument("--json", type=Path, dest="json_out")
        command.add_argument("--lang", choices=("en", "zh"), default="en")
        command.add_argument("--force", action="store_true")
        command.add_argument("--changes-only", action="store_true", help="omit unchanged file rows from HTML only")
    parser.epilog = command_guide(entries)
    args = parser.parse_args(argv)
    try:
        if args.command == "demo":
            return demo()
        if args.command == "literal-name-review":
            from .literal_name_delivery import review
            try:result=review(args.source,args.delivered,args.rule)
            except (OSError,ValueError,TypeError) as error:raise ReceiptError(str(error)) from error
            print(json.dumps(result,ensure_ascii=True,indent=2))
            return int(not result["matches"])
        if args.command == "wheel-review":
            from .wheel_review import inspect, ReviewUnavailable
            try:
                result=inspect(args.wheel,args.require_universal,args.console_contract,args.dependency_contract,args.require_dependency_contract_sha256,args.require_coinstalled_libs,args.require_elf64_machine,args.require_posix_script_case_unique,args.require_windows_launcher_unique)
            except ReviewUnavailable as error:
                raise ReceiptError(str(error)) from error
            print(json.dumps(result,sort_keys=True))
            return int(not result["matched"])
        if args.command == "wheel-resource-review":
            from .wheel_resource_review import main as resource_main
            return resource_main([str(args.wheel), str(args.contract), "--require-contract-sha256", args.require_contract_sha256], require_pin=True)
        if args.command == "wheel-set-review":
            from .wheel_set_spread_review import inspect
            try:result=inspect(args.wheels,max_member=args.max_member_mib*1024*1024)
            except ValueError as error:raise ReceiptError(str(error)) from error
            print(json.dumps(result,sort_keys=True));return int(not result["matched"])
        if args.command == "wheel-dependency-contract":
            from .wheel_dependency_review import compile_contract
            try:
                result=compile_contract(args.approved,args.out,args.require_approved_sha256)
            except Exception as error:
                raise ReceiptError("dependency contract unavailable: "+type(error).__name__) from error
            print(json.dumps(result,sort_keys=True))
            return 0
        if args.command == "pip-origin-review":
            from .pip_origin_review import review
            try:result=review(args.contract,args.dist_info,args.require_contract_sha256)
            except (OSError,ValueError,TypeError,RecursionError) as error:raise ReceiptError("pip origin declaration unavailable: "+type(error).__name__) from error
            print(json.dumps(result,sort_keys=True));return int(not result["matched"])
        if args.command == "pip-intent-review":
            from .pip_intent_review import review
            try:result=review(args.contract,args.report,args.require_contract_sha256)
            except Exception as error:raise ReceiptError("pip intent evidence unavailable: "+type(error).__name__) from error
            print(json.dumps(result,sort_keys=True));return int(not result["matched"])
        if args.command == "pip-intent-lock":
            from .pip_intent_review import compile_intent
            try:result=compile_intent(args.contract,args.out_dir,args.require_contract_sha256)
            except (OSError,ValueError,TypeError,RecursionError) as error:raise ReceiptError("pip intent lock unavailable: "+type(error).__name__) from error
            print(json.dumps(result,sort_keys=True));return 0
        if args.command == "pip-plan-review":
            from .pip_plan_review import review
            try:result=review(args.contract,args.report,args.require_contract_sha256,args.wheelhouse,require_coinstalled_libs=args.require_coinstalled_libs,max_member_mib=args.max_member_mib)
            except Exception as error:raise ReceiptError("pip plan evidence unavailable: "+type(error).__name__) from error
            print(json.dumps(result,sort_keys=True));return int(not result["matched"])
        if args.command == "wheel-import-contract":
            from .import_origin_review import compile_contract
            try:result=compile_contract(args.wheel,args.require_approved_sha256,args.module,args.root_index,args.out)
            except Exception as error:raise ReceiptError("approved wheel import contract unavailable: "+type(error).__name__) from error
            print(json.dumps(result,sort_keys=True));return 0
        if args.command == "import-origin-review":
            from .import_origin_review import review
            try:result=review(args.contract,args.require_contract_sha256,args.root)
            except Exception as error:raise ReceiptError("import origin evidence unavailable: "+type(error).__name__) from error
            print(json.dumps(result,sort_keys=True));return int(not result["matched"])
        if args.command == "pip-plan-matrix-review":
            from .pip_plan_matrix import review,exit_code
            try:result=review(args.contract,args.require_contract_sha256,args.report)
            except Exception as error:raise ReceiptError("pip plan matrix unavailable: "+type(error).__name__) from error
            print(json.dumps(result,sort_keys=True));return exit_code(result)
        if args.command == "uv-lock-review":
            from .uv_lock_review import review_path
            try:result=review_path(args.contract,args.lock,args.require_contract_sha256)
            except Exception as error:raise ReceiptError("exact uv lock evidence unavailable: "+type(error).__name__) from error
            print(json.dumps(result,sort_keys=True));return int(not result["matched"])
        if args.command == "uv-runtime-review":
            from .uv_runtime_review import review_path
            try:result=review_path(args.approved,args.metadata,args.require_contract_sha256)
            except (OSError,ValueError,TypeError,RecursionError,OverflowError) as error:raise ReceiptError("uv runtime evidence unavailable: "+type(error).__name__) from error
            print(json.dumps(result,sort_keys=True));return int(not result["matches"])
        if args.command == "python-build-manifest":
            from .python_build_manifest import review_path,exit_code
            try:result=review_path(args.selection,args.manifest,args.manifest_tag,args.require_manifest_sha256,args.require_selection_sha256,args.archive)
            except (OSError,ValueError,TypeError,KeyError,RecursionError) as error:raise ReceiptError("Python build manifest unavailable: "+type(error).__name__) from error
            print(json.dumps(result,sort_keys=True));return exit_code(result)
        if args.command == "uv-python-candidate":
            from .uv_python_candidate import review_path,exit_code
            try:result=review_path(args.catalog,args.policy,args.require_catalog_sha256,args.expect_key,args.expect_url)
            except (OSError,ValueError,TypeError,RecursionError,OverflowError) as error:raise ReceiptError("uv Python candidate unavailable: "+type(error).__name__) from error
            print(json.dumps(result,sort_keys=True));return exit_code(result)
        if args.command == "uv-version-suffix-review":
            from .uv_version_profile import review_path
            try:result=review_path(args.contract,args.require_contract_sha256)
            except (OSError,ValueError,TypeError,RecursionError,OverflowError) as error:raise ReceiptError("uv suffix evidence unavailable: "+type(error).__name__) from error
            print(json.dumps(result,sort_keys=True));return int(not result["matched"])
        if args.command == "tokenizer-roundtrip-review":
            from .tokenizer_roundtrip import review_path
            try:result=review_path(args.approved,args.candidate,args.require_approved_sha256)
            except (OSError,ValueError,TypeError,RecursionError,OverflowError) as error:raise ReceiptError("tokenizer roundtrip evidence unavailable: "+type(error).__name__) from error
            print(json.dumps(result,sort_keys=True));return int(not result["matched"])
        if args.command == "tokenizer-capability-review":
            from .tokenizer_capability import review_path
            try:result=review_path(args.approved,args.candidate,args.require_approved_sha256)
            except (OSError,ValueError,TypeError,RecursionError,OverflowError) as error:raise ReceiptError("tokenizer capability evidence unavailable: "+type(error).__name__) from error
            print(json.dumps(result,sort_keys=True));return int(not result["matched"])
        if args.command == "pip-lock":
            from .pip_plan_review import compile_requirements
            try:result=compile_requirements(args.contract,args.out,args.require_contract_sha256)
            except Exception as error:raise ReceiptError("pip lock unavailable: "+type(error).__name__) from error
            print(json.dumps(result,sort_keys=True));return 0
        if args.command == "pip-local-source-contract":
            from .local_lock_review import capture
            try:result=capture(args.root,args.lock,args.out,args.require_lock_sha256)
            except Exception as error:raise ReceiptError("local lock evidence unavailable: "+type(error).__name__) from error
            print(json.dumps(result,sort_keys=True));return 0
        if args.command == "pip-local-source-review":
            from .local_lock_review import review
            try:result=review(args.root,args.lock,args.contract,args.require_contract_sha256)
            except Exception as error:raise ReceiptError("local lock evidence unavailable: "+type(error).__name__) from error
            print(json.dumps(result,sort_keys=True));return int(not result["matched"])
        if args.command == "pip-local-lock-rebase":
            from .local_lock_rebase import rebase
            try:result=rebase(args.root,args.source,args.destination,args.require_lock_sha256)
            except Exception as error:raise ReceiptError("local lock rebase unavailable: "+type(error).__name__) from error
            print(json.dumps(result,sort_keys=True));return 0
        if args.command == "node-import-review":
            from .node_import_review import review
            try:result=review(args.root,args.contract,args.require_contract_sha256)
            except Exception as error:raise ReceiptError("Node import origin unavailable: "+type(error).__name__) from error
            print(json.dumps(result,sort_keys=True));return int(not result["matched"])
        if args.command == "npm-export-review":
            from .npm_export_review import run
            return run(args.archive,args.contract,args.require_contract_sha256)
        if args.command == "npm-bin-review":
            from .npm_bin_review import run
            return run(args.root,args.contract,args.require_contract_sha256,args.windows_cmd_shim)
        if args.command == "npm-bin-lock-review":
            from .npm_bin_lock_review import run
            return run(args.lock,args.require_lock_sha256)
        if args.command == "sqlite-fk-review":
            from .sqlite_fk_review import run
            return run(args.database,args.contract,args.require_contract_sha256)
        if args.command == "gltf-triangle-review":
            from .gltf_triangle_review import run
            return run(args.approved,args.received,args.require_approved_sha256,default_morph_pose=args.default_morph_pose)
        if args.command == "compose-storage-review":
            from .compose_storage_review import run
            return run(args)
        if args.command == "model-input-review":
            from .model_input_review import run
            return run(args)
        if args.command == "safetensors-index-review":
            from .safetensors_index_review import review_path
            try:result=review_path(args.index,args.shard,args.require_index_sha256)
            except (OSError,ValueError,TypeError,KeyError,RecursionError,OverflowError) as error:raise ReceiptError("Safetensors index evidence unavailable: "+type(error).__name__) from error
            print(json.dumps(result,sort_keys=True));return int(not result["matches"])
        if args.command == "gguf-shard-review":
            from .gguf_shard_review import run_args
            return run_args(args)
        if args.command == "gguf-header-review":
            from .gguf_header_review import run_args
            return run_args(args)
        if args.command == "wheel-plugin-review":
            from .wheel_plugin_review import run_args
            return run_args(args)
        if args.command == "wheel-command-review":
            from .wheel_command_review import run_args
            return run_args(args)
        if args.command == "generation-stop-review":
            from .generation_stop_review import run_args
            return run_args(args)
        if args.command == "oci-platform-review":
            from .oci_platform_review import run_args
            return run_args(args)
        if args.command == "oci-layer-review":
            from .oci_layer_review import run_args
            return run_args(args)
        if args.command == "oci-path-review":
            from .oci_path_projection import run_args
            return run_args(args)
        if args.command == "oci-layout-delivery-review":
            from .oci_layout_delivery import run_args
            return run_args(args)
        if args.command == "padded-token-capture":
            from .padded_token_review import run_capture
            return run_capture(args)
        if args.command == "padded-token-review":
            from .padded_token_review import run_review
            return run_review(args)
        if args.command == "overflow-window-review":
            from .overflow_window_review import run_review
            return run_review(args)
        if args.command == "chat-token-review":
            from .chat_token_review import run_review
            return run_review(args)
        if args.command == "wheel-target-review":
            from .wheel_target_review import run_args
            return run_args(args)
        if args.command == "pip-target-review":
            from .pip_target_review import run_args
            return run_args(args)
        if args.command == "scan":
            if args.label is not None and not args.label.strip():
                raise ReceiptError("Label must not be empty.")
            check_outputs([args.out], [], args.folder, args.force)
            manifest = scan(args.folder, args.label)
            data = (json.dumps(manifest, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
            write_bytes(args.out, data, args.force)
            print_status(f"Scanned {len(manifest['files'])} files -> {args.out}")
            return 0
        if args.command == "windows-names":
            result = windows_names(load_manifest(args.manifest))
            print(json.dumps(result, ensure_ascii=True, indent=2))
            return int(bool(result["review_count"]))
        if args.command == "portability":
            result = portability(load_manifest(args.manifest))
            print(json.dumps(result, ensure_ascii=True, indent=2))
            return int(bool(result["collision_groups"]))
        outputs = [args.html] + ([args.json_out] if args.json_out else [])
        inputs = [args.before, args.after] if args.command == "compare" else [args.manifest]
        check_outputs(outputs, inputs, args.folder if args.command == "verify" else None, args.force)
        pin = getattr(args, "require_manifest_sha256", None)
        before = load_manifest(inputs[0], expected_sha256=pin)
        after = load_manifest(args.after) if args.command == "compare" else scan(args.folder)
        result = compare(before, after, mode=args.command)
        if pin is not None:
            result["verified_manifest_sha256"] = pin
        # Render AND encode every requested output before opening either file.
        # I/O errors are still possible; this prevents partial writes on encoding errors.
        with tempfile.TemporaryFile(mode="w+b") as html:
            for chunk in iter_render(result, args.lang, changes_only=args.changes_only):
                html.write(chunk.encode("utf-8"))
            html.flush()
            html.seek(0)
            if args.json_out:
                data = (json.dumps(result, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
            _write_output(args.html, lambda stream: shutil.copyfileobj(html, stream), args.force)
            if args.json_out:
                write_bytes(args.json_out, data, args.force)
        print(" | ".join(f"{key}: {value}" for key, value in result["counts"].items()))
        print_status(f"HTML report -> {args.html}")
        return 0 if result["matches"] else 1
    except (ReceiptError, OSError, UnicodeError) as error:
        print_status(f"PackReceipt: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
