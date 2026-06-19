from __future__ import annotations

from jm_worker.downloads import (
    DEFAULT_OUTPUT_FORMAT,
    OUTPUT_FORMATS,
    DownloadManager,
)
from jm_worker.errors import WorkerError
from jm_worker.settings_store import SettingsStore


# Setting keys persisted in the store. download_dir falls back to the manager's
# current directory and default_output_format falls back to the worker default.
KEY_DOWNLOAD_DIR = "download_dir"
KEY_DEFAULT_OUTPUT_FORMAT = "default_output_format"


class SettingsService:
    """Reads and writes worker settings, applying side effects on update.

    The store is the source of truth for persisted values; the download manager
    holds the live download directory so a change takes effect for new tasks
    without a restart.
    """

    def __init__(self, store: SettingsStore, download_manager: DownloadManager) -> None:
        self._store = store
        self._manager = download_manager

    def get_settings(self) -> dict[str, str]:
        return {
            KEY_DOWNLOAD_DIR: self._store.get(
                KEY_DOWNLOAD_DIR, self._manager.download_dir
            ),
            KEY_DEFAULT_OUTPUT_FORMAT: self._store.get(
                KEY_DEFAULT_OUTPUT_FORMAT, DEFAULT_OUTPUT_FORMAT
            ),
        }

    def update_settings(self, payload: dict) -> dict[str, str]:
        if KEY_DOWNLOAD_DIR in payload:
            self._set_download_dir(payload[KEY_DOWNLOAD_DIR])
        if KEY_DEFAULT_OUTPUT_FORMAT in payload:
            self._set_default_output_format(payload[KEY_DEFAULT_OUTPUT_FORMAT])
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
