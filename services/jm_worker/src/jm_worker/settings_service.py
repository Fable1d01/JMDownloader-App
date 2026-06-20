from __future__ import annotations

from jm_worker.downloads import (
    DEFAULT_IMAGE_THREADS,
    DEFAULT_MAX_CONCURRENT,
    DEFAULT_OUTPUT_FORMAT,
    OUTPUT_FORMATS,
    DownloadManager,
    clamp_image_threads,
    clamp_max_concurrent,
)
from jm_worker.errors import WorkerError
from jm_worker.settings_store import SettingsStore


# Setting keys persisted in the store. download_dir falls back to the manager's
# current directory and default_output_format falls back to the worker default.
KEY_DOWNLOAD_DIR = "download_dir"
KEY_DEFAULT_OUTPUT_FORMAT = "default_output_format"
KEY_MAX_CONCURRENT = "max_concurrent_downloads"
KEY_IMAGE_THREADS = "image_threads"


class SettingsService:
    """Reads and writes worker settings, applying side effects on update.

    The store is the source of truth for persisted values; the download manager
    holds the live download directory so a change takes effect for new tasks
    without a restart.
    """

    def __init__(self, store: SettingsStore, download_manager: DownloadManager) -> None:
        self._store = store
        self._manager = download_manager

    def get_settings(self) -> dict[str, object]:
        return {
            KEY_DOWNLOAD_DIR: self._store.get(
                KEY_DOWNLOAD_DIR, self._manager.download_dir
            ),
            KEY_DEFAULT_OUTPUT_FORMAT: self._store.get(
                KEY_DEFAULT_OUTPUT_FORMAT, DEFAULT_OUTPUT_FORMAT
            ),
            # Concurrency settings are integers; the manager holds the clamped
            # live values, so report those rather than the raw stored strings.
            KEY_MAX_CONCURRENT: self._manager.max_concurrent,
            KEY_IMAGE_THREADS: self._manager.image_threads,
        }

    def update_settings(self, payload: dict) -> dict[str, object]:
        if KEY_DOWNLOAD_DIR in payload:
            self._set_download_dir(payload[KEY_DOWNLOAD_DIR])
        if KEY_DEFAULT_OUTPUT_FORMAT in payload:
            self._set_default_output_format(payload[KEY_DEFAULT_OUTPUT_FORMAT])
        if KEY_MAX_CONCURRENT in payload:
            self._set_max_concurrent(payload[KEY_MAX_CONCURRENT])
        if KEY_IMAGE_THREADS in payload:
            self._set_image_threads(payload[KEY_IMAGE_THREADS])
        return self.get_settings()

    def _set_download_dir(self, value) -> None:
        download_dir = str(value or "").strip()
        if not download_dir:
            raise WorkerError(
                code="invalid_download_dir",
                message="下载目录不能为空。",
                detail="",
                retryable=False,
                status_code=400,
            )
        self._store.set(KEY_DOWNLOAD_DIR, download_dir)
        self._manager.set_download_dir(download_dir)

    def _set_default_output_format(self, value) -> None:
        output_format = str(value or "").strip().lower()
        if output_format not in OUTPUT_FORMATS:
            raise WorkerError(
                code="invalid_output_format",
                message="不支持的输出格式。",
                detail=f"{value}（支持：{', '.join(OUTPUT_FORMATS)}）",
                retryable=False,
                status_code=400,
            )
        self._store.set(KEY_DEFAULT_OUTPUT_FORMAT, output_format)

    def _set_max_concurrent(self, value) -> None:
        # clamp keeps the value in the supported range; store the clamped int as
        # a string and apply it live so queued tasks may start immediately.
        clamped = clamp_max_concurrent(value)
        self._store.set(KEY_MAX_CONCURRENT, str(clamped))
        self._manager.set_max_concurrent(clamped)

    def _set_image_threads(self, value) -> None:
        clamped = clamp_image_threads(value)
        self._store.set(KEY_IMAGE_THREADS, str(clamped))
        self._manager.set_image_threads(clamped)
