# Packaged Worker CJK SSL Startup Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Ensure the frozen Windows worker starts from paths containing CJK characters while preserving valid user CA configuration.

**Architecture:** A PyInstaller runtime hook configures `SSL_CERT_FILE` before application imports. It preserves an existing valid file and otherwise points to the certifi bundle collected inside `sys._MEIPASS`; the Windows packaging flow then runs the frozen worker from a temporary CJK path as an end-to-end regression check.

**Tech Stack:** Python 3.12, unittest/pytest, PyInstaller 6, certifi, Bash packaging script, Flutter Windows.

---

## File Structure

- Create `services/jm_worker/pyi_rth_ssl_cert.py`: packaging-only startup hook that establishes a usable CA path before `curl_cffi` imports.
- Create `services/jm_worker/tests/test_pyi_rth_ssl_cert.py`: isolated tests for environment precedence, fallback, and missing-bundle errors.
- Modify `services/jm_worker/jm_worker.spec`: explicitly collect certifi data and register the runtime hook.
- Create `services/jm_worker/tests/test_packaged_worker_startup.py`: opt-in end-to-end smoke test for a built worker copied under a CJK path.
- Modify `scripts/package_windows.sh`: execute the smoke test immediately after freezing the worker and before building Flutter.

### Task 1: Configure CA Before Frozen Imports

**Files:**
- Create: `services/jm_worker/tests/test_pyi_rth_ssl_cert.py`
- Create: `services/jm_worker/pyi_rth_ssl_cert.py`
- Modify: `services/jm_worker/jm_worker.spec:14-55`

- [ ] **Step 1: Write the failing runtime-hook tests**

Create `services/jm_worker/tests/test_pyi_rth_ssl_cert.py`:

```python
import os
import runpy
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


HOOK_PATH = Path(__file__).resolve().parents[1] / "pyi_rth_ssl_cert.py"


class SslCertRuntimeHookTest(unittest.TestCase):
    def _run_hook(self, bundle_root: Path, ssl_cert_file: str | None):
        environment = os.environ.copy()
        if ssl_cert_file is None:
            environment.pop("SSL_CERT_FILE", None)
        else:
            environment["SSL_CERT_FILE"] = ssl_cert_file

        with patch.dict(os.environ, environment, clear=True):
            with patch.object(sys, "_MEIPASS", str(bundle_root), create=True):
                runpy.run_path(str(HOOK_PATH), run_name="__pyinstaller_runtime_hook__")
                return os.environ.get("SSL_CERT_FILE")

    def test_preserves_existing_valid_ssl_cert_file(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            custom_ca = root / "custom-ca.pem"
            custom_ca.write_text("custom", encoding="utf-8")
            bundled_ca = root / "certifi" / "cacert.pem"
            bundled_ca.parent.mkdir()
            bundled_ca.write_text("bundled", encoding="utf-8")

            result = self._run_hook(root, str(custom_ca))

            self.assertEqual(result, str(custom_ca))

    def test_uses_bundled_ca_when_ssl_cert_file_is_missing(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            bundled_ca = root / "certifi" / "cacert.pem"
            bundled_ca.parent.mkdir()
            bundled_ca.write_text("bundled", encoding="utf-8")

            result = self._run_hook(root, None)

            self.assertEqual(result, str(bundled_ca))

    def test_replaces_invalid_ssl_cert_file_with_bundled_ca(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            bundled_ca = root / "certifi" / "cacert.pem"
            bundled_ca.parent.mkdir()
            bundled_ca.write_text("bundled", encoding="utf-8")

            result = self._run_hook(root, str(root / "missing.pem"))

            self.assertEqual(result, str(bundled_ca))

    def test_reports_missing_bundled_ca(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)

            with self.assertRaisesRegex(RuntimeError, "Bundled CA file is missing"):
                self._run_hook(root, None)


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Run the focused tests and verify RED**

Run from `services/jm_worker`:

```powershell
.\.venv\Scripts\python.exe -B -m pytest -p no:cacheprovider tests\test_pyi_rth_ssl_cert.py -v
```

Expected: four failures caused by `pyi_rth_ssl_cert.py` not existing, proving the tests exercise the missing hook.

- [ ] **Step 3: Add the minimal runtime hook**

Create `services/jm_worker/pyi_rth_ssl_cert.py`:

```python
import os
import sys
from pathlib import Path


def _configure_ssl_cert_file() -> None:
    configured = os.environ.get("SSL_CERT_FILE")
    if configured and Path(configured).is_file():
        return

    bundle_root = Path(sys._MEIPASS)
    bundled_ca = bundle_root / "certifi" / "cacert.pem"
    if not bundled_ca.is_file():
        raise RuntimeError(f"Bundled CA file is missing: {bundled_ca}")

    os.environ["SSL_CERT_FILE"] = str(bundled_ca)


_configure_ssl_cert_file()
```

- [ ] **Step 4: Run the focused tests and verify GREEN**

Run:

```powershell
.\.venv\Scripts\python.exe -B -m pytest -p no:cacheprovider tests\test_pyi_rth_ssl_cert.py -v
```

Expected: `4 passed` with no errors.

- [ ] **Step 5: Wire the hook and certifi data into PyInstaller**

Update `services/jm_worker/jm_worker.spec` imports and collection setup:

```python
from PyInstaller.utils.hooks import collect_all, collect_data_files

datas = collect_data_files("certifi")
```

Keep the existing `collect_all` loop and set the `Analysis` runtime hooks:

```python
a = Analysis(
    ["src/jm_worker/__main__.py"],
    pathex=["src"],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    runtime_hooks=["pyi_rth_ssl_cert.py"],
    excludes=["pytest", "PyInstaller"],
    noarchive=False,
)
```

- [ ] **Step 6: Run the worker unit suite**

Run:

```powershell
.\.venv\Scripts\python.exe -B -m pytest -p no:cacheprovider
```

Expected: all worker tests pass, including the four new hook tests.

- [ ] **Step 7: Commit the runtime-hook change**

```powershell
git add services/jm_worker/pyi_rth_ssl_cert.py services/jm_worker/jm_worker.spec services/jm_worker/tests/test_pyi_rth_ssl_cert.py
git commit -m "fix: configure CA before frozen worker imports"
```

### Task 2: Lock the Fix with a CJK Packaging Smoke Test

**Files:**
- Create: `services/jm_worker/tests/test_packaged_worker_startup.py`
- Modify: `scripts/package_windows.sh:6-55`

- [ ] **Step 1: Write the opt-in packaged-worker smoke test**

Create `services/jm_worker/tests/test_packaged_worker_startup.py`:

```python
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path


DIST_ENV = "JM_WORKER_DIST_DIR"


@unittest.skipUnless(os.environ.get(DIST_ENV), f"set {DIST_ENV} to test a frozen worker")
class PackagedWorkerStartupTest(unittest.TestCase):
    def test_starts_from_cjk_path(self):
        source = Path(os.environ[DIST_ENV]).resolve()
        executable_name = "jm_worker.exe" if os.name == "nt" else "jm_worker"
        self.assertTrue((source / executable_name).is_file(), source)

        with tempfile.TemporaryDirectory(prefix="jm_worker_中文路径_") as temp_dir:
            temp_root = Path(temp_dir)
            worker_dir = temp_root / "worker"
            shutil.copytree(source, worker_dir)

            environment = os.environ.copy()
            environment.pop("SSL_CERT_FILE", None)
            environment["JM_DATA_DIR"] = str(temp_root / "数据")
            environment["JM_DOWNLOAD_DIR"] = str(temp_root / "下载")

            process = subprocess.Popen(
                [str(worker_dir / executable_name)],
                cwd=worker_dir,
                env=environment,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                encoding="utf-8",
            )
            try:
                stdout, stderr = process.communicate(input="", timeout=20)
            except subprocess.TimeoutExpired:
                process.kill()
                stdout, stderr = process.communicate()
                self.fail(f"worker startup timed out\nstdout:\n{stdout}\nstderr:\n{stderr}")

            self.assertEqual(process.returncode, 0, stderr)
            output_lines = stdout.splitlines()
            self.assertTrue(output_lines, stderr)
            startup = json.loads(output_lines[0])
            self.assertEqual(startup["type"], "worker-started")
            self.assertEqual(startup["host"], "127.0.0.1")
            self.assertGreater(startup["port"], 0)


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Run the smoke test against the existing frozen artifact and verify RED**

Run from `services/jm_worker` before rebuilding:

```powershell
$env:JM_WORKER_DIST_DIR = (Resolve-Path .\dist\jm_worker).Path
.\.venv\Scripts\python.exe -B -m pytest -p no:cacheprovider tests\test_packaged_worker_startup.py -v
```

Expected: FAIL with the existing `ssl.get_default_verify_paths()` `UnicodeDecodeError`, proving the regression test catches the reported bug.

- [ ] **Step 3: Rebuild the frozen worker with the new runtime hook**

Run:

```powershell
.\.venv\Scripts\python.exe -m PyInstaller --noconfirm jm_worker.spec
```

Expected: exit code 0 and `dist/jm_worker/jm_worker.exe` regenerated with the runtime hook and certifi data.

- [ ] **Step 4: Re-run the smoke test and verify GREEN**

Run:

```powershell
$env:JM_WORKER_DIST_DIR = (Resolve-Path .\dist\jm_worker).Path
.\.venv\Scripts\python.exe -B -m pytest -p no:cacheprovider tests\test_packaged_worker_startup.py -v
```

Expected: `1 passed`; the copied executable emits `worker-started` and exits cleanly after stdin closes.

- [ ] **Step 5: Make the packaging flow run the smoke test automatically**

In `scripts/package_windows.sh`, change the progress count to five stages and add immediately after the PyInstaller command:

```bash
echo ">> [2/5] smoke testing frozen worker from a CJK path"
JM_WORKER_DIST_DIR="$WORKER_DIR/dist/jm_worker" \
  "$VENV_PY" -B -m pytest -p no:cacheprovider \
  "$WORKER_DIR/tests/test_packaged_worker_startup.py" -q
```

Renumber the Flutter build, staging, and zip messages to `[3/5]`, `[4/5]`, and `[5/5]` respectively.

- [ ] **Step 6: Run the exact packaging smoke command**

Run from the repository root:

```powershell
$env:JM_WORKER_DIST_DIR = (Resolve-Path services\jm_worker\dist\jm_worker).Path
services\jm_worker\.venv\Scripts\python.exe -B -m pytest -p no:cacheprovider services\jm_worker\tests\test_packaged_worker_startup.py -q
```

Expected: `1 passed`.

- [ ] **Step 7: Commit the smoke-test integration**

```powershell
git add services/jm_worker/tests/test_packaged_worker_startup.py scripts/package_windows.sh
git commit -m "test: smoke test packaged worker from CJK path"
```

### Task 3: Full Verification

**Files:**
- Verify only; no source changes expected.

- [ ] **Step 1: Run the complete worker suite**

Run from `services/jm_worker`:

```powershell
.\.venv\Scripts\python.exe -B -m pytest -p no:cacheprovider
```

Expected: all tests pass; the packaged smoke test is skipped when `JM_WORKER_DIST_DIR` is not set.

- [ ] **Step 2: Smoke test the frozen worker from its normal ASCII build path**

Run from `services/jm_worker`:

```powershell
$reviewData = Join-Path ([System.IO.Path]::GetTempPath()) "jm-worker-ascii-verification"
$env:JM_DATA_DIR = $reviewData
$env:JM_DOWNLOAD_DIR = Join-Path $reviewData "downloads"
'' | .\dist\jm_worker\jm_worker.exe
```

Expected: exit code 0 after printing one `worker-started` JSON line.

- [ ] **Step 3: Run Flutter tests**

Run from `apps/flutter_desktop`:

```powershell
D:\flutter\bin\flutter.bat test
```

Expected: exit code 0 with all Flutter tests passing.

- [ ] **Step 4: Run the complete Windows packaging flow**

Run from the repository root in Git Bash:

```bash
bash scripts/package_windows.sh
```

Expected: all five stages succeed, including the CJK smoke test, and `dist/JMDownloader-windows-0.1.0.zip` is regenerated.

- [ ] **Step 5: Inspect final repository state**

Run:

```powershell
git status --short
git log -4 --oneline
```

Expected: only the pre-existing untracked `.idea/` remains; the latest commits are the design, implementation plan, runtime-hook fix, and smoke-test integration.
