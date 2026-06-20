from __future__ import annotations

import json
import os
import sys

from jm_worker.downloads import (
    DEFAULT_DOWNLOAD_DIR,
    DEFAULT_IMAGE_THREADS,
    DEFAULT_MAX_CONCURRENT,
    DownloadManager,
)
from jm_worker.http_app import create_server
from jm_worker.paths import default_data_dir
from jm_worker.services import WorkerService
from jm_worker.settings_service import (
    KEY_DOWNLOAD_DIR,
    KEY_IMAGE_THREADS,
    KEY_MAX_CONCURRENT,
    SettingsService,
)
from jm_worker.settings_store import SettingsStore
from jm_worker.task_store import TaskStore


HOST = "127.0.0.1"

DEFAULT_DATA_DIR = default_data_dir()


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
    # jmcomic logs every API call to stdout via a StreamHandler. Flutter reads
    # only the startup line and then stops draining stdout, so on Windows the
    # ~64KB pipe buffer eventually fills and the next log write blocks the
    # worker thread forever (search hangs). Silence that logging at the source.
    from jmcomic import disable_jm_log

    disable_jm_log()

    service = WorkerService()
    download_dir = os.environ.get("JM_DOWNLOAD_DIR", DEFAULT_DOWNLOAD_DIR)
    data_dir = os.environ.get("JM_DATA_DIR", DEFAULT_DATA_DIR)
    os.makedirs(data_dir, exist_ok=True)
    store = TaskStore(os.path.join(data_dir, "tasks.db"))
    settings_store = SettingsStore(os.path.join(data_dir, "settings.db"))
    # A persisted download_dir overrides the env/default, so a directory chosen
    # in the settings page survives restarts.
    download_dir = settings_store.get(KEY_DOWNLOAD_DIR, download_dir)
    # Restore the persisted concurrency settings so they survive a restart.
    max_concurrent = settings_store.get(KEY_MAX_CONCURRENT, DEFAULT_MAX_CONCURRENT)
    image_threads = settings_store.get(KEY_IMAGE_THREADS, DEFAULT_IMAGE_THREADS)
    download_manager = DownloadManager(
        download_dir=download_dir,
        store=store,
        max_concurrent=max_concurrent,
        image_threads=image_threads,
    )
    settings_service = SettingsService(settings_store, download_manager)
    server = create_server(HOST, 0, service, download_manager, settings_service)
    _, port = server.server_address
    print(build_startup_message(port), flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        return 0
    finally:
        server.server_close()
        store.close()
        settings_store.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
