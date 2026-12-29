"""One read-only receipt for an ordinary, settled and trusted local wheel."""
import configparser
import csv
import hashlib
import io
from pathlib import Path
import zipfile
import zlib

from .wheel_record import review as review_record, MAX_BYTES
from .wheel_tag_review import review_declarations as review_tags
from .wheel_entrypoint_review import decode_contract, review_declarations as review_entries


from .wheel_dependency_review import decode_contract as decode_dependencies, review_declarations as review_dependencies


class ReviewUnavailable(ValueError):
    pass


def inspect(path, require_universal=False, console_contract=None, dependency_contract=None, dependency_pin=None, require_coinstalled_libs=False, require_elf64_machine=None, require_posix_script_case_unique=False, require_windows_launcher_unique=False):
    try:
        path=Path(path)
        if not path.is_file():
            raise ValueError("local regular wheel required")
        with path.open("rb") as stream:
            raw=stream.read(MAX_BYTES+1)
        if len(raw)>MAX_BYTES:
            raise ValueError("wheel byte budget")
        expected=None
        if console_contract is not None:
            contract=Path(console_contract)
            if not contract.is_file():
                raise ValueError("ordinary approved contract required")
            with contract.open("rb") as stream:
                expected=decode_contract(stream.read(128*1024+1))
            if not expected:
                raise ValueError("nonempty approved console scripts required")
        dep=None
        if dependency_pin is not None and dependency_contract is None:
            raise ValueError("dependency pin requires contract")
        if dependency_contract is not None:
            contract=Path(dependency_contract)
            if not contract.is_file():raise ValueError("ordinary dependency contract required")
            with contract.open("rb") as stream:
                dep=decode_dependencies(stream.read(128*1024+1),dependency_pin)
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            record=review_record(archive)
            checks={"record":record,
                    "compatibility":review_tags(archive,path.name,record,require_universal)}
            if require_elf64_machine is not None:
                from .wheel_elf_review import review as review_elf
                checks["elf64_machine"]=review_elf(archive,record,checks["compatibility"],require_elf64_machine)
            if require_posix_script_case_unique:
                from .wheel_script_case_review import review as review_script_case
                checks["posix_script_case_unique"]=review_script_case(archive,record)
            if require_windows_launcher_unique:
                from .wheel_script_case_review import review_windows_launchers
                checks["windows_launcher_unique"]=review_windows_launchers(archive,record)
            if expected is not None:
                checks["console_scripts"]=review_entries(archive,expected,record)
            if require_coinstalled_libs:
                from .wheel_spread_review import review as review_spread
                checks["coinstalled_library_paths"]=review_spread(archive,record)
            if dep is not None:
                checks["dependencies"]=review_dependencies(archive,*dep,record)
        return {"scope":"wheel_review","artifact_sha256":hashlib.sha256(raw).hexdigest(),
                "matched":all(check["matched"] for check in checks.values()),
                "checks":checks}
    except (OSError,ValueError,RuntimeError,configparser.Error,csv.Error,
            zipfile.BadZipFile,NotImplementedError,zlib.error,EOFError,KeyError,RecursionError) as exc:
        raise ReviewUnavailable("wheel review unavailable: "+type(exc).__name__) from exc
