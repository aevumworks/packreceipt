"""Reproduce file-picker scoped receipt checks in installed Chrome."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
PAGE = ROOT / "examples/verify-folder-in-browser.html"

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def snapshot(folder):
    return {p.relative_to(folder).as_posix(): sha(p) for p in folder.rglob("*") if p.is_file()}

def replay(root, chrome):
    from playwright.sync_api import sync_playwright
    approved, received = root / "approved", root / "received"
    for folder in (approved, received):
        folder.mkdir()
        (folder / "说明.txt").write_bytes(b"AAAA")
        (folder / ".metadata").write_bytes(b"meta")
        (folder / "report.json").write_bytes(b"{}")
    original = snapshot(approved)
    def cli(*args, expected=0):
        p = subprocess.run([sys.executable, "-S", "-B", "-m", "packreceipt", *map(str,args)],
                           cwd=ROOT, capture_output=True, text=True, timeout=30)
        assert p.returncode == expected, (p.returncode, p.stderr)
    manifest = root / "manifest.json"
    cli("scan", approved, "--out", manifest)
    pin = sha(manifest)
    def native(case, expected):
        report = root / (case + ".json")
        cli("verify", manifest, received, "--require-manifest-sha256", pin,
            "--html", root / (case + ".html"), "--json", report, expected=expected)
        return json.loads(report.read_text(encoding="utf-8"))["counts"]
    cases = {}
    with sync_playwright() as p:
        with p.chromium.launch(executable_path=chrome, headless=True, chromium_sandbox=True,
                               args=["--disable-background-networking","--no-first-run"]) as browser:
            page = browser.new_page(viewport={"width":900,"height":650})
            requested_urls=[]
            page.on("request", lambda request: requested_urls.append(request.url))
            chrome_version = browser.version
            page.goto(PAGE.as_uri())
            assert not page.locator("#save-report").is_enabled()
            def run(case, receipt=manifest, expected=pin, folder=received):
                page.locator("#receipt").set_input_files(receipt)
                page.locator("#pin").fill(expected)
                page.locator("#folder").set_input_files(folder)
                page.locator("#review").click()
                deadline = time.monotonic() + 15
                while not (page.locator("#review").is_enabled() and page.locator("#result").inner_text().startswith("{")):
                    if time.monotonic() > deadline:
                        raise RuntimeError("review timeout")
                    time.sleep(.05)
                result = json.loads(page.locator("#result").inner_text())
                assert result["full_filesystem_verified"] is False
                assert "Full directory NOT verified." in page.locator("#scope-status").inner_text()
                if result["matches"] is not None:
                    assert page.locator("#save-report").is_enabled()
                    with page.expect_download(timeout=10000) as pending:
                        page.locator("#save-report").click()
                    download = pending.value
                    assert download.suggested_filename == "packreceipt-picked-review.json"
                    saved = root / (case + "-browser-download.json")
                    download.save_as(saved)
                    assert saved.read_text(encoding="utf-8") == page.locator("#result").inner_text() + "\n"
                    assert json.loads(saved.read_bytes()) == result
                    assert str(root) not in saved.read_text(encoding="utf-8")
                else:
                    assert not page.locator("#save-report").is_enabled()
                if "approved_manifest_sha256" in result:
                    assert result.pop("approved_manifest_sha256") == expected
                    result["pin_matches"] = True
                cases[case] = result
                return result
            assert run("complete")["matches"] is True
            assert native("native_complete", 0)["unchanged"] == 3
            page.locator("#pin").fill("0"*64)
            assert page.locator("#result").inner_text() == "Inputs changed. Verify again."
            assert not page.locator("#save-report").is_enabled()
            assert run("wrong_pin", expected="0"*64)["matches"] is None
            (received/"说明.txt").write_bytes(b"BBBB")
            (received/"report.json").unlink()
            (received/"unexpected.txt").write_bytes(b"x")
            changed_snapshot = snapshot(received)
            changed = run("changed_missing_extra")
            assert changed["modified"] == ["说明.txt"] and changed["missing"] == ["report.json"]
            assert changed["unexpected"] == ["unexpected.txt"] and changed["unchanged"] == 1
            native_counts = native("native_changed", 1)
            assert [native_counts[k] for k in ("modified","removed","added","unchanged")] == [1,1,1,1]
            stale = root/"stale.json"
            cli("scan", received, "--out", stale)
            assert run("stale_receipt", stale)["matches"] is None
            raw = manifest.read_bytes()
            invalid = {
                "duplicate": raw.replace(b'"algorithm": "sha256"', b'"algorithm": "sha256", "algorithm": "sha256"', 1),
                "escaped_duplicate": raw.replace(b'"algorithm": "sha256"', b'"algorithm": "sha256", "\\u0061lgorithm": "sha256"', 1),
                "noninteger": raw.replace(b'"size": 4', b'"size": 4.0', 1),
                "unsafe_integer": raw.replace(b'"size": 4', b'"size": 9007199254740993', 1),
            }
            doc = json.loads(raw)
            doc["files"].append({**doc["files"][0], "path": doc["files"][0]["path"]+"/child"})
            invalid["path_conflict"] = json.dumps(doc).encode()
            for name, data in invalid.items():
                assert data != raw
                bad = root/(name+".json")
                bad.write_bytes(data)
                assert run(name, bad, sha(bad))["matches"] is None
            assert snapshot(received) == changed_snapshot
            assert snapshot(approved) == original
            assert sha(manifest) == pin
            assert not any(u.startswith(("http://","https://")) for u in requested_urls)
    return {"chrome":chrome_version,"cases":cases,"native_changed_counts":native_counts,
            "input_snapshots_unchanged_by_review":True,"changed_pin_cleared_result":True,
            "downloaded_visible_valid_reports":2,"invalid_or_stale_download_disabled":True,
            "page_observed_http_requests":0}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--browser", default="google-chrome")
    args = parser.parse_args()
    chrome = shutil.which(args.browser)
    if not chrome:
        parser.error("installed Chrome required")
    with tempfile.TemporaryDirectory() as tmp:
        print(json.dumps(replay(Path(tmp), chrome), ensure_ascii=True, indent=2, sort_keys=True))

if __name__ == "__main__":
    main()
