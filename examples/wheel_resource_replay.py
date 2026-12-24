"""Build and install two tiny fictional wheels, with no index or dependencies."""
import base64
import csv
import hashlib
import io
import zipfile
import json
from pathlib import Path
import os
import subprocess
import sys
from tempfile import TemporaryDirectory
from wheel_resource_review import review

CONFIG = """[build-system]
requires = ["setuptools", "wheel"]
build-backend = "setuptools.build_meta"

[project]
name = "receiptfixture"
version = "0.0.1"

[tool.setuptools]
packages = ["receiptfixture"]
include-package-data = false
"""
PAYLOAD = b'{"expected":3}\n'
SOURCE = ('from importlib.resources import files\n'
          'def schema():\n'
          '    return files(__package__).joinpath("data/schema.json").read_text(encoding="utf8")\n')


def replay():
    rows = []
    with TemporaryDirectory() as d:
        base = Path(d)
        for variant in ("omitted", "complete"):
            source = base / variant / "src"
            package = source / "receiptfixture"
            data = package / "data"
            data.mkdir(parents=True)
            pyproject = CONFIG
            if variant == "complete":
                pyproject += '\n[tool.setuptools.package-data]\nreceiptfixture = ["data/*.json"]\n'
            (source / "pyproject.toml").write_text(pyproject, encoding="utf-8")
            (package / "__init__.py").write_text(SOURCE, encoding="utf-8")
            (data / "schema.json").write_bytes(PAYLOAD)
            wheel_dir = source.parent / "wheel"
            wheel_dir.mkdir()
            env = dict(os.environ, PIP_NO_INDEX="1", PIP_DISABLE_PIP_VERSION_CHECK="1")
            build = subprocess.run([sys.executable, "-m", "pip", "wheel", "--no-index",
                                    "--no-deps", "--no-build-isolation", "--wheel-dir",
                                    str(wheel_dir), str(source)], env=env, capture_output=True, check=True)
            wheel, = wheel_dir.glob("*.whl")
            with zipfile.ZipFile(wheel) as archive:
                record, = [n for n in archive.namelist() if n.endswith(".dist-info/RECORD")]
                entries = list(csv.reader(io.StringIO(archive.read(record).decode("utf-8"))))
                if (archive.testzip() is not None or len(entries) != len(archive.namelist())
                        or {r[0] for r in entries} != set(archive.namelist())):
                    raise RuntimeError("fictional wheel RECORD coverage disagrees")
                for filename, digest, size in entries:
                    if filename == record:
                        if digest or size:
                            raise RuntimeError("unexpected fictional self-record")
                        continue
                    content = archive.read(filename)
                    expected_digest = "sha256=" + base64.urlsafe_b64encode(
                        hashlib.sha256(content).digest()).decode().rstrip("=")
                    if digest != expected_digest or size != str(len(content)):
                        raise RuntimeError("fictional wheel RECORD contents disagree")
            install_dir = source.parent / "installed"
            install = subprocess.run([sys.executable, "-m", "pip", "install", "--no-index",
                                      "--no-deps", "--target", str(install_dir), str(wheel)],
                                     env=env, capture_output=True, check=True)
            runtime = subprocess.run([sys.executable, "-c",
                                      "import receiptfixture; print(receiptfixture.schema())"],
                                     cwd=base, env=dict(env, PYTHONPATH=str(install_dir)),
                                     capture_output=True, text=True)
            resource = review(wheel, {"receiptfixture/data/schema.json":
                                      hashlib.sha256(PAYLOAD).hexdigest()})
            if variant == "complete":
                if runtime.returncode != 0 or runtime.stdout.strip() != PAYLOAD.decode().strip() or not resource["matched"]:
                    raise RuntimeError("complete control failed")
            else:
                if runtime.returncode == 0 or "FileNotFoundError" not in runtime.stderr or resource["matched"]:
                    raise RuntimeError("omitted-resource control did not reproduce")
            rows.append({"variant": variant, "build_exit": build.returncode,
                         "install_exit": install.returncode, "runtime_exit": runtime.returncode,
                         "record_rows_verified": len(entries),
                         "resource_review": resource})
    return rows


if __name__ == "__main__":
    print(json.dumps(replay(), indent=2))
