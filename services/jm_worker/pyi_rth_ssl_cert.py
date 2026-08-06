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
