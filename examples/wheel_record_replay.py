"""Build one real local PackReceipt wheel and vary only its RECORD in disposable copies."""
import base64
import csv
import hashlib
import io
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import zipfile

ROOT = Path(__file__).resolve().parents[1]
TARGET = "packreceipt/core.py"


def replay():
    results = []
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        out = root / "wheel"
        out.mkdir()
        subprocess.run([sys.executable, str(ROOT/"scripts/build_wheel.py"),
                        "--out-dir", str(out)], check=True, capture_output=True)
        wheel, = out.glob("*.whl")
        with zipfile.ZipFile(wheel) as source:
            record, = [n for n in source.namelist() if n.endswith(".dist-info/RECORD")]
            original = list(csv.reader(io.StringIO(source.read(record).decode("utf-8"))))
            for variant in ("valid", "omitted", "wrong_hash", "wrong_size", "duplicate"):
                rows = [r.copy() for r in original]
                row, = [r for r in rows if r[0] == TARGET]
                correct = row.copy()
                if variant == "omitted":
                    rows.remove(row)
                elif variant == "wrong_hash":
                    row[1] = "sha256=" + base64.urlsafe_b64encode(bytes(32)).decode().rstrip("=")
                elif variant == "wrong_size":
                    row[2] = str(int(row[2])+1)
                elif variant == "duplicate":
                    rows.append(row.copy())
                text = io.StringIO(newline="")
                csv.writer(text).writerows(rows)
                dest = root/variant
                dest.mkdir()
                modified = dest/wheel.name
                with zipfile.ZipFile(modified, "w", compression=zipfile.ZIP_DEFLATED) as archive:
                    for info in source.infolist():
                        data = text.getvalue().encode("utf-8") if info.filename == record else source.read(info)
                        archive.writestr(info, data)
                with zipfile.ZipFile(modified) as check:
                    assert check.testzip() is None
                    assert all(check.read(n) == source.read(n) for n in source.namelist() if n != record)
                before = hashlib.sha256(modified.read_bytes()).hexdigest()
                check = subprocess.run([sys.executable, str(ROOT/"scripts/wheel_record.py"), str(modified)],
                                       capture_output=True, text=True)
                assert check.returncode == (0 if variant == "valid" else 1)
                installed = dest/"installed"
                proc = subprocess.run([sys.executable, "-m", "pip", "install", "--no-index",
                                       "--no-deps", "--no-compile", "--no-cache-dir",
                                       "--disable-pip-version-check", "--target", str(installed), str(modified)],
                                      capture_output=True, cwd=dest, timeout=120)
                assert proc.returncode == 0, proc.stderr
                assert (installed/TARGET).read_bytes() == source.read(TARGET)
                installed_record, = installed.glob("*.dist-info/RECORD")
                with installed_record.open(encoding="utf-8", newline="") as stream:
                    kept = [r for r in csv.reader(stream) if r[0] == TARGET]
                expected = [[TARGET,"",""]] if variant == "omitted" else (
                    [correct,correct] if variant == "duplicate" else [row])
                assert kept == expected, (variant,kept)
                assert hashlib.sha256(modified.read_bytes()).hexdigest() == before
                results.append({"variant":variant, "pip_exit":proc.returncode,
                                "installed_bytes_match":True, "receipt_exit":check.returncode,
                                "installed_record":kept, "receipt":json.loads(check.stdout)})
    return results


if __name__ == "__main__":
    print(json.dumps(replay(), indent=2))
