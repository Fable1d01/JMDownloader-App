from __future__ import annotations

import json
import os
import sys

from jm_worker.downloads import DEFAULT_DOWNLOAD_DIR, DownloadManager
from jm_worker.http_app import create_server
from jm_worker.services import WorkerService


HOST = "127.0.0.1"


def build_startup_message(port: int) -> str:
    return json.dumps(
        {
            "type": "worker-started",
            "host": HOST,
            "port": port,
            "base_url": f"http://{HOST}:{port}",
        },
        ensure_ascii=False,
    )


def main() -> int:
    service = WorkerService()
    download_dir = os.environ.get("JM_DOWNLOAD_DIR", DEFAULT_DOWNLOAD_DIR)
    download_manager = DownloadManager(download_dir=download_dir)
    server = create_server(HOST, 0, service, download_manager)
    _, port = server.server_address
    print(build_startup_message(port), flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        return 0
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
