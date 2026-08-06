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
