"""Test what directory selection exposes, not the complete filesystem."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
PAGE = ROOT / "examples/verify-folder-in-browser.html"

def replay(root, chrome):
    from playwright.sync_api import sync_playwright
    if os.name != "posix":
        raise RuntimeError("POSIX symlink fixture required")
    def directory(label, direct=True, nested=False):
        folder = root / label
        folder.mkdir()
        if direct:
            (folder / "file.txt").write_bytes(b"example")
        if nested:
            (folder / "target").mkdir()
            (folder / "target/item.txt").write_bytes(b"nested")
        return folder
    approved = directory("approved")
    plain = directory("plain")
    empty_child = directory("empty_child")
    (empty_child / "empty_subdir").mkdir()
    empty = directory("empty", direct=False)
    linked = directory("linked")
    (linked / "alias.txt").symlink_to("file.txt")
    nested_plain = directory("nested_plain", nested=True)
    nested_linked = directory("nested_linked", nested=True)
    (nested_linked / "alias").symlink_to("target", target_is_directory=True)
    def scan(folder, output):
        return subprocess.run([sys.executable, "-S", "-B", "-m", "packreceipt", "scan",
                               str(folder), "--out", str(output)], cwd=ROOT,
                              capture_output=True, text=True, timeout=30).returncode
    manifest = root / "approved.json"
    assert scan(approved, manifest) == 0
    pin = hashlib.sha256(manifest.read_bytes()).hexdigest()
    observed = {}
    with sync_playwright() as p:
        with p.chromium.launch(executable_path=chrome, headless=True, chromium_sandbox=True,
                               args=["--disable-background-networking","--no-first-run"]) as browser:
            page = browser.new_page()
            page.goto(PAGE.as_uri())
            page.locator("#receipt").set_input_files(manifest)
            page.locator("#pin").fill(pin)
            for folder in (plain, empty_child, empty, linked, nested_plain, nested_linked):
                name = folder.name
                native_exit = scan(folder, root / (name + ".json"))
                assert native_exit == (2 if name in {"linked","nested_linked"} else 0)
                page.locator("#folder").set_input_files(folder, timeout=5000)
                entries = page.locator("#folder").evaluate(
                    "(el)=>Array.from(el.files).map(f=>({path:f.webkitRelativePath,size:f.size})).sort((a,b)=>a.path.localeCompare(b.path))")
                paths = [entry["path"].split("/",1)[1] for entry in entries]
                page.locator("#review").click()
                deadline = time.monotonic() + 15
                while not (page.locator("#review").is_enabled() and page.locator("#result").inner_text().startswith("{")):
                    if time.monotonic() > deadline:
                        raise RuntimeError("review timeout")
                    time.sleep(.05)
                report = json.loads(page.locator("#result").inner_text())
                report.pop("approved_manifest_sha256", None)
                assert report["full_filesystem_verified"] is False
                assert "Full directory NOT verified." in page.locator("#scope-status").inner_text()
                if name in {"plain","empty_child"}:
                    assert paths == ["file.txt"] and report["matches"] is True
                elif name == "empty":
                    assert paths == [] and report["matches"] is None
                elif name == "nested_plain":
                    assert sorted(paths) == ["file.txt","target/item.txt"]
                    assert report["matches"] is False and report["unexpected"] == ["target/item.txt"]
                # Symlink enumeration can differ between browsers and versions.
                # A positive match is scoped to the actual selected file list,
                # never an assertion that the native directory is safe.
                elif report["matches"] is True:
                    assert paths == ["file.txt"]
                observed[name] = {"native_scan_exit":native_exit,"picker_paths":paths,"result":report}
            return {"chrome":browser.version,"cases":observed}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--browser", default="google-chrome")
    args = parser.parse_args()
    chrome = shutil.which(args.browser)
    if not chrome:
        parser.error("installed Chrome required")
    with tempfile.TemporaryDirectory() as tmp:
        print(json.dumps(replay(Path(tmp), chrome),ensure_ascii=True,indent=2,sort_keys=True))

if __name__ == "__main__":
    main()
