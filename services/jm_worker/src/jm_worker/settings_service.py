from __future__ import annotations

from jm_worker.downloads import (
    DEFAULT_IMAGE_THREADS,
    DEFAULT_MAX_CONCURRENT,
    DEFAULT_OUTPUT_FORMAT,
    IMAGE_FORMATS,
    OUTPUT_FORMATS,
    DownloadManager,
    clamp_image_threads,
    clamp_max_concurrent,
    coerce_bool,
    normalize_image_format,
)
from jm_worker.errors import WorkerError
from jm_worker.settings_store import SettingsStore


# 持久化在 store 中的设置键。download_dir 回退到 manager 当前的目录，
# default_output_format 回退到 worker 默认值。
KEY_DOWNLOAD_DIR = "download_dir"
KEY_DEFAULT_OUTPUT_FORMAT = "default_output_format"
KEY_MAX_CONCURRENT = "max_concurrent_downloads"
KEY_IMAGE_THREADS = "image_threads"
KEY_IMAGE_FORMAT = "image_format"
KEY_DEFAULT_MERGE = "default_merge"


class SettingsService:
    """读取并写入 worker 设置，并在更新时应用相应的副作用。

    store 是已持久化值的唯一可信来源；download manager 持有实时的下载目录，
    因此修改会立即对新任务生效，无需重启。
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
            # 并发设置是整数；manager 持有限幅后的实时值，因此上报这些值而非
            # 存储中的原始字符串。
            KEY_MAX_CONCURRENT: self._manager.max_concurrent,
            KEY_IMAGE_THREADS: self._manager.image_threads,
            # manager 持有归一化后的实时格式，因此上报该值。
            KEY_IMAGE_FORMAT: self._manager.image_format,
            # merge 开关的布尔默认值；manager 持有实时值。
            KEY_DEFAULT_MERGE: self._manager.default_merge,
        }

    def update_settings(self, payload: dict) -> dict[str, object]:
        # 先校验整份 payload，再写入任何一项。否则一次 PUT 里前面的字段已落库、
        # 后面的字段（如空的 download_dir）校验失败抛出异常，会留下“部分已保存、
        # 部分失败”的不一致状态——而客户端只看到整体失败。会抛异常的只有
        # download_dir（不能为空）和 default_output_format（枚举校验）；其余字段
        # 走 clamp / normalize / coerce 容错，永不抛。这里只预检会抛的两项。
        if KEY_DOWNLOAD_DIR in payload:
            self._validate_download_dir(payload[KEY_DOWNLOAD_DIR])
        if KEY_DEFAULT_OUTPUT_FORMAT in payload:
            self._validate_output_format(payload[KEY_DEFAULT_OUTPUT_FORMAT])

        if KEY_DOWNLOAD_DIR in payload:
            self._set_download_dir(payload[KEY_DOWNLOAD_DIR])
        if KEY_DEFAULT_OUTPUT_FORMAT in payload:
            self._set_default_output_format(payload[KEY_DEFAULT_OUTPUT_FORMAT])
        if KEY_MAX_CONCURRENT in payload:
            self._set_max_concurrent(payload[KEY_MAX_CONCURRENT])
        if KEY_IMAGE_THREADS in payload:
            self._set_image_threads(payload[KEY_IMAGE_THREADS])
        if KEY_IMAGE_FORMAT in payload:
            self._set_image_format(payload[KEY_IMAGE_FORMAT])
        if KEY_DEFAULT_MERGE in payload:
            self._set_default_merge(payload[KEY_DEFAULT_MERGE])
        return self.get_settings()

    @staticmethod
    def _validate_download_dir(value) -> str:
        download_dir = str(value or "").strip()
        if not download_dir:
            raise WorkerError(
                code="invalid_download_dir",
                message="下载目录不能为空。",
                detail="",
                retryable=False,
                status_code=400,
            )
        return download_dir

    @staticmethod
    def _validate_output_format(value) -> str:
        output_format = str(value or "").strip().lower()
        if output_format not in OUTPUT_FORMATS:
            raise WorkerError(
                code="invalid_output_format",
                message="不支持的输出格式。",
                detail=f"{value}（支持：{', '.join(OUTPUT_FORMATS)}）",
                retryable=False,
                status_code=400,
            )
        return output_format

    def _set_download_dir(self, value) -> None:
        download_dir = self._validate_download_dir(value)
        self._store.set(KEY_DOWNLOAD_DIR, download_dir)
        self._manager.set_download_dir(download_dir)

    def _set_default_output_format(self, value) -> None:
        output_format = self._validate_output_format(value)
        self._store.set(KEY_DEFAULT_OUTPUT_FORMAT, output_format)

    def _set_max_concurrent(self, value) -> None:
        # clamp 会把值限制在支持的范围内；将限幅后的整数以字符串形式存储，并实时
        # 应用，使排队中的任务可以立即开始。
        clamped = clamp_max_concurrent(value)
        self._store.set(KEY_MAX_CONCURRENT, str(clamped))
        self._manager.set_max_concurrent(clamped)

    def _set_image_threads(self, value) -> None:
        clamped = clamp_image_threads(value)
        self._store.set(KEY_IMAGE_THREADS, str(clamped))
        self._manager.set_image_threads(clamped)

    def _set_image_format(self, value) -> None:
        # normalize 会把未知值强制归一为默认值而不是拒绝，与并发限幅的做法一致；
        # 存储并应用归一化后的格式，使新的下载立即采用它。
        normalized = normalize_image_format(value)
        self._store.set(KEY_IMAGE_FORMAT, normalized)
        self._manager.set_image_format(normalized)

    def _set_default_merge(self, value) -> None:
        # 该开关是布尔值；以 "1"/"0" 形式持久化（store 只保存字符串），
        # 并实时应用，使新的下载默认采用所选的打包方式。
        flag = coerce_bool(value)
        self._store.set(KEY_DEFAULT_MERGE, "1" if flag else "0")
        self._manager.set_default_merge(flag)
