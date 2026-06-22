from __future__ import annotations

import os
import sqlite3
import threading
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass

from jm_worker.errors import WorkerError
from jm_worker.models import DownloadTaskResponse
from jm_worker.paths import default_download_dir
from jm_worker.services import normalize_album_id


DEFAULT_DOWNLOAD_DIR = default_download_dir()

# worker 能够生成的输出格式。"images" 是下载图片的纯目录；其他格式对应 jmcomic 插件。
OUTPUT_FORMATS = ("images", "pdf", "zip")
DEFAULT_OUTPUT_FORMAT = "images"

# 同时可运行的下载任务数量。超出的任务保持 "queued" 状态，直到有空闲槽位释放。
# 1..10 的范围对桌面应用来说是合理的上限。
DEFAULT_MAX_CONCURRENT = 3
MIN_MAX_CONCURRENT = 1
MAX_MAX_CONCURRENT = 10

# 单个任务内并行下载图片的数量。这是 jmcomic 最接近「速度」控制的设置：
# 值越高越快，但对带宽/CPU 的压力也越大。与 jmcomic 自身的默认值 30 保持一致。
DEFAULT_IMAGE_THREADS = 30
MIN_IMAGE_THREADS = 1
MAX_IMAGE_THREADS = 50

# 每一页保存时使用的图片文件格式。JM 提供的是 webp，而许多查看器对其支持不佳，
# 因此我们默认转码为 PNG。jmcomic 从 download.image.suffix 读取目标后缀，并在其与
# 源格式不同时通过 PIL 转换；"webp" 则保留源格式不做转换。
IMAGE_FORMATS = ("png", "jpg", "webp")
DEFAULT_IMAGE_FORMAT = "png"

# pdf/zip 下载是把每个章节合并成单个文件，还是每个章节保留一个文件。
# 默认按章节分文件；合并需显式开启。
DEFAULT_MERGE = False


def normalize_image_format(value) -> str:
    text = str(value or "").strip().lower().lstrip(".")
    if text == "jpeg":
        text = "jpg"
    if text not in IMAGE_FORMATS:
        return DEFAULT_IMAGE_FORMAT
    return text


def coerce_bool(value, default: bool = False) -> bool:
    """从 JSON 请求体和 store 中解析宽松的布尔值。

    设置 store 把所有内容都保存为字符串，而 JSON 载荷可能携带真正的布尔值或
    字符串；将两者都归一化为 Python 布尔值。
    """
    if isinstance(value, bool):
        return value
    if value is None:
        return default
    if isinstance(value, str):
        return value.strip().lower() in ("1", "true", "yes", "on")
    return bool(value)


def clamp_max_concurrent(value) -> int:
    try:
        number = int(value)
    except (TypeError, ValueError):
        return DEFAULT_MAX_CONCURRENT
    return max(MIN_MAX_CONCURRENT, min(MAX_MAX_CONCURRENT, number))


def clamp_image_threads(value) -> int:
    try:
        number = int(value)
    except (TypeError, ValueError):
        return DEFAULT_IMAGE_THREADS
    return max(MIN_IMAGE_THREADS, min(MAX_IMAGE_THREADS, number))


class DownloadCancelled(Exception):
    """在 jmcomic hook 内部抛出，用于中止进行中的下载。"""


@dataclass(frozen=True)
class DownloadSpec:
    album_id: str
    photo_ids: list[str]
    download_dir: str
    output_format: str = DEFAULT_OUTPUT_FORMAT
    image_threads: int = DEFAULT_IMAGE_THREADS
    image_format: str = DEFAULT_IMAGE_FORMAT
    merge: bool = DEFAULT_MERGE


class _TaskState:
    """单个下载任务的可变、线程安全的状态。"""

    def __init__(
        self,
        task_id: str,
        album_id: str,
        photo_ids: Sequence[str],
        output_dir: str,
        output_format: str = DEFAULT_OUTPUT_FORMAT,
        merge: bool = DEFAULT_MERGE,
    ) -> None:
        self.task_id = task_id
        self.album_id = album_id
        self.photo_ids = list(photo_ids)
        self.output_dir = output_dir
        self.output_format = output_format
        self.merge = merge
        self.status = "queued"
        self.title = ""
        self.downloaded = 0
        self.total = 0
        self.error = ""
        self.started_at: float | None = None
        self.finished_at: float | None = None
        self.cancel_event = threading.Event()
        self.lock = threading.Lock()

    def mark_running(self) -> None:
        with self.lock:
            self.status = "running"
            self.started_at = time.time()

    def reset_for_retry(self) -> None:
        with self.lock:
            self.status = "queued"
            self.downloaded = 0
            self.total = 0
            self.error = ""
            self.started_at = None
            self.finished_at = None
            self.cancel_event = threading.Event()

    def snapshot(self) -> DownloadTaskResponse:
        with self.lock:
            return DownloadTaskResponse(
                task_id=self.task_id,
                album_id=self.album_id,
                photo_ids=list(self.photo_ids),
                status=self.status,
                downloaded=self.downloaded,
                total=self.total,
                error=self.error,
                title=self.title,
                output_dir=self.output_dir,
                output_format=self.output_format,
                merge=self.merge,
                started_at=self.started_at,
                finished_at=self.finished_at,
            )


class ProgressSink:
    """钩子（hook）在此上报进度；计数器由 manager 持有。"""

    def __init__(self, task: _TaskState) -> None:
        self._task = task

    def set_title(self, title) -> None:
        text = str(title or "").strip()
        if not text:
            return
        with self._task.lock:
            self._task.title = text

    def add_total(self, count) -> None:
        try:
            delta = int(count)
        except (TypeError, ValueError):
            return
        with self._task.lock:
            self._task.total += delta

    def image_done(self) -> None:
        with self._task.lock:
            self._task.downloaded += 1


def _build_progress_downloader(
    sink: ProgressSink,
    cancel_event: threading.Event,
    by_photo: bool,
    keep_photo_ids: set[str] | None = None,
):
    from jmcomic import JmDownloader

    class _ProgressDownloader(JmDownloader):
        def do_filter(self, detail):
            # 仅用于「合并 + 选择部分章节」的路径：让整本相册走 download_album
            # （这样 after_album 看到的是一个合并后的集合），但只保留所选的章节。
            # 其他路径不会改动 detail。
            if keep_photo_ids is not None and detail.is_album():
                return [
                    photo
                    for photo in detail
                    if str(photo.photo_id) in keep_photo_ids
                ]
            return detail

        def before_album(self, album):
            super().before_album(album)
            sink.set_title(getattr(album, "name", ""))
            if not by_photo:
                sink.add_total(getattr(album, "page_count", 0))

        def before_photo(self, photo):
            if cancel_event.is_set():
                raise DownloadCancelled()
            super().before_photo(photo)
            if by_photo:
                sink.set_title(getattr(photo, "name", ""))
                sink.add_total(len(photo))

        def before_image(self, image, img_save_path):
            if cancel_event.is_set():
                raise DownloadCancelled()
            super().before_image(image, img_save_path)
            # 续传 / 重试场景：jmcomic 默认开启缓存（download.cache=True），已存在
            # 的图片会在 download_by_image_detail 里提前 return，绝不会触发
            # after_image，因此 image_done 不会被调用。但 total 仍按完整页数计数，
            # 于是进度会永远停在「本次新下载数 / 总数」、到不了 100%。在这里把这些
            # 被跳过的已存在图片补计入 downloaded，使进度与磁盘实际状态一致。
            # 注意：仅命中缓存且文件已存在时跳过；标志在调用 before_image 前由
            # jmcomic 设好，用 getattr 兼容不同版本。
            if getattr(image, "cache", False) and getattr(image, "exists", False):
                sink.image_done()

        def after_image(self, image, img_save_path):
            super().after_image(image, img_save_path)
            sink.image_done()

    return _ProgressDownloader


def _apply_output_format(
    option, output_format: str, output_dir: str, merge: bool = DEFAULT_MERGE
) -> None:
    """挂载用于生成所请求输出格式的 jmcomic 插件。

    "images" 不会改动纯图片目录；"pdf"/"zip" 则注册对应的插件。

    hook 分组控制打包的粒度：
      - merge=False → after_photo，它每个章节触发一次（即便是整本相册下载时也是
        如此），因此每个章节会成为各自独立的文件。img2pdf 按 photo id 命名，zip
        按 photo title 命名；两者在各章节内都是唯一的。
      - merge=True → after_album，jmcomic 在此把所有已下载的章节合并成一个以相册
        命名的文件。
    """
    plugin_key = {"pdf": "img2pdf", "zip": "zip"}.get(output_format)
    if plugin_key is None:
        return
    group = "after_album" if merge else "after_photo"
    # img2pdf/zip 插件默认把输出目录设为 os.getcwd()，这会把 PDF/ZIP 倾倒到仓库
    # 根目录而非下载文件夹。显式固定该目录（img2pdf 读取 pdf_dir，zip 读取
    # zip_dir），使产物落在 output_dir 下与其图片相邻。
    dir_key = "pdf_dir" if plugin_key == "img2pdf" else "zip_dir"
    kwargs = {dir_key: output_dir}
    if merge:
        # 在 after_album 上，插件被调用时 album=<album>、photo=None。它们默认的
        # filename_rule 读取 photo 字段（img2pdf 用 "Pid"，zip 用 "Ptitle"），在
        # photo 缺失时会出错。改为以相册命名合并后的产物。
        kwargs["filename_rule"] = "Aid" if plugin_key == "img2pdf" else "Atitle"
    existing = list(option.plugins.get(group, []))
    # jmcomic 默认会吞掉插件失败：缺少依赖或校验错误只会被记录，于是任务会在没有
    # 生成任何 PDF/ZIP 的情况下报告成功。强制打开两道闸门（safe=False 让
    # call_all_plugin 重新抛出；valid="raise" 在参数校验失败时抛出），使损坏的
    # 插件以失败任务的形式暴露出来，而不是静默地什么都不做。
    existing.append({
        "plugin": plugin_key,
        "safe": False,
        "valid": "raise",
        "kwargs": kwargs,
    })
    option.plugins[group] = existing


def _default_download_runner(spec: DownloadSpec, sink: ProgressSink, cancel_event: threading.Event) -> None:
    import jmcomic

    option = jmcomic.JmOption.default()
    option.dir_rule.base_dir = spec.download_dir
    # jmcomic 最接近「速度」控制的设置：单个任务内并行抓取图片的数量。值越高越快，
    # 但对带宽/CPU 的压力也越大。jmcomic 从 download.threading.image 读取该值。
    option.download.threading.image = spec.image_threads
    # 目标图片文件格式。jmcomic 读取 download.image.suffix，并在其与源格式（JM 提供
    # webp）不同时通过 PIL 转码。前导点是必需的；gif 无论如何都保留其原始格式。
    option.download.image.suffix = f".{spec.image_format}"

    selected = list(spec.photo_ids)
    # "merge" 通过 after_album hook 把每个章节打包成一个文件；否则每个章节经由
    # after_photo 各自独立打包。只要下载的是部分章节，进度就按章节计数（使总数与
    # 过滤后的集合匹配，进度条能够到达 100%）；只有整本相册一次性下载时，才按相册
    # 页数计数。
    by_photo_progress = bool(selected)
    _apply_output_format(option, spec.output_format, spec.download_dir, spec.merge)

    if spec.merge:
        # 合并模式始终经由 download_album，使 after_album hook 在整本相册上触发一次。
        # 当只选择了部分章节时，do_filter 仅保留这些 photo，合并后的文件依然恰好覆盖
        # 所选范围。
        downloader_cls = _build_progress_downloader(
            sink, cancel_event, by_photo_progress, keep_photo_ids=set(selected) or None
        )
        jmcomic.download_album(spec.album_id, option=option, downloader=downloader_cls)
        return

    downloader_cls = _build_progress_downloader(sink, cancel_event, by_photo_progress)
    if selected:
        for photo_id in selected:
            if cancel_event.is_set():
                raise DownloadCancelled()
            jmcomic.download_photo(photo_id, option=option, downloader=downloader_cls)
    else:
        jmcomic.download_album(spec.album_id, option=option, downloader=downloader_cls)


DownloadRunner = Callable[[DownloadSpec, ProgressSink, threading.Event], None]


class DownloadManager:
    def __init__(
        self,
        download_dir: str | None = None,
        runner: DownloadRunner | None = None,
        store=None,
        max_concurrent: int = DEFAULT_MAX_CONCURRENT,
        image_threads: int = DEFAULT_IMAGE_THREADS,
        image_format: str = DEFAULT_IMAGE_FORMAT,
        default_merge: bool = DEFAULT_MERGE,
    ) -> None:
        self._download_dir = os.path.abspath(download_dir or DEFAULT_DOWNLOAD_DIR)
        self._runner = runner or _default_download_runner
        self._store = store
        self._tasks: dict[str, _TaskState] = {}
        self._lock = threading.Lock()
        self._counter = self._initial_counter()
        self._max_concurrent = clamp_max_concurrent(max_concurrent)
        self._image_threads = clamp_image_threads(image_threads)
        self._image_format = normalize_image_format(image_format)
        self._default_merge = coerce_bool(default_merge, DEFAULT_MERGE)
        # 等待槽位的任务 id 的 FIFO 队列，以及当前占用槽位的任务计数。
        # 这道闸门最多让 _max_concurrent 个任务同时运行。
        self._queue: list[str] = []
        self._running = 0

    @property
    def download_dir(self) -> str:
        with self._lock:
            return self._download_dir

    @property
    def max_concurrent(self) -> int:
        with self._lock:
            return self._max_concurrent

    @property
    def image_threads(self) -> int:
        with self._lock:
            return self._image_threads

    @property
    def image_format(self) -> str:
        with self._lock:
            return self._image_format

    @property
    def default_merge(self) -> bool:
        with self._lock:
            return self._default_merge

    def set_max_concurrent(self, value) -> None:
        # 提高上限可能为排队中的任务腾出槽位，因此之后调用 pump。
        with self._lock:
            self._max_concurrent = clamp_max_concurrent(value)
        self._pump()

    def set_image_threads(self, value) -> None:
        # 新的下载会采用该改动；进行中的任务保留各自的线程数。
        with self._lock:
            self._image_threads = clamp_image_threads(value)

    def set_image_format(self, value) -> None:
        # 新的下载会采用该改动；进行中的任务保留各自的格式。
        with self._lock:
            self._image_format = normalize_image_format(value)

    def set_default_merge(self, value) -> None:
        # 创建时未显式指定 merge 标志的新下载会采用该值；
        # 进行中的任务保留它们创建时的设置。
        with self._lock:
            self._default_merge = coerce_bool(value, DEFAULT_MERGE)

    def set_download_dir(self, download_dir: str) -> None:
        # 新下载会立即采用该变更；已经创建的任务保留它们启动时的目录
        # （存储在 _TaskState 上）。
        with self._lock:
            self._download_dir = os.path.abspath(download_dir)

    def _initial_counter(self) -> int:
        # 让任务编号从已持久化的最大值继续递增，使重启后绝不会复用某个 task id。
        if self._store is None:
            return 0
        highest = 0
        for task in self._store.list_tasks():
            suffix = task.task_id.rsplit("-", 1)[-1]
            if suffix.isdigit():
                highest = max(highest, int(suffix))
        return highest

    def _persist(self, task: _TaskState) -> None:
        if self._store is None:
            return
        # 任务可能在下载线程收尾（_finish → _persist）的同时被 delete_task /
        # clear_history 从 _tasks 移除并删库。save 用的是 upsert，若此时仍写入，
        # 会把刚删掉的记录重新 INSERT 回去（“复活”）。因此写库前先确认任务仍被管理。
        #
        # 关键：sqlite 的 save（commit）绝不能放进 _lock 临界区，否则每次持久化都
        # 会和调度逻辑（_pump/create/_start_thread）争抢同一把锁并被串行化，把写库
        # commit 推迟到内存状态翻转之后很久——重启/重连读到的状态会落后于内存。
        # 这里 _lock 只用于一次瞬时的 in 判断；真正的写库在锁外进行（store 自带锁，
        # 线程安全）。删除与该检查之间仍可能有极窄的竞态窗口，但代价从“每次持久化
        # 都串行化”降回基线水平。
        snapshot = task.snapshot()
        with self._lock:
            still_managed = task.task_id in self._tasks
        if not still_managed:
            return
        try:
            self._store.save(snapshot)
        except sqlite3.Error:
            # worker 关闭期间 store 被关闭，绝不能让一个晚结束的下载线程崩溃。
            pass

    def create_download(
        self,
        raw_album_id: str,
        photo_ids: Sequence[str] | None = None,
        output_format: str = DEFAULT_OUTPUT_FORMAT,
        merge: bool | None = None,
    ) -> DownloadTaskResponse:
        album_id = normalize_album_id(raw_album_id)
        normalized_photos = [normalize_album_id(pid) for pid in (photo_ids or [])]
        output_format = self._validate_output_format(output_format)

        with self._lock:
            # 当调用方未指定 merge 时，默认采用 manager 配置的默认值；
            # 显式传入的按任务值始终优先。
            task_merge = self._default_merge if merge is None else coerce_bool(merge)
            self._counter += 1
            task_id = f"task-{self._counter}"
            task = _TaskState(
                task_id,
                album_id,
                normalized_photos,
                self._download_dir,
                output_format,
                task_merge,
            )
            self._tasks[task_id] = task

        self._persist(task)

        self._enqueue(task_id)
        return task.snapshot()

    @staticmethod
    def _validate_output_format(output_format: str) -> str:
        value = (output_format or DEFAULT_OUTPUT_FORMAT).strip().lower()
        if value not in OUTPUT_FORMATS:
            raise WorkerError(
                code="invalid_output_format",
                message="不支持的输出格式。",
                detail=f"{output_format}（支持：{', '.join(OUTPUT_FORMATS)}）",
                retryable=False,
                status_code=400,
            )
        return value

    def _enqueue(self, task_id: str) -> None:
        # 追加到等待队列，并在并发上限允许的范围内尽可能多地启动任务。
        # 任务会保持 "queued" 状态，直到有空闲槽位释放。
        with self._lock:
            self._queue.append(task_id)
        self._pump()

    def _pump(self) -> None:
        # 在仍有空闲槽位时启动排队中的任务。一个在真正运行前就被取消的任务，
        # 会在此处直接结束，而不占用槽位。
        to_start: list[_TaskState] = []
        to_cancel: list[_TaskState] = []
        with self._lock:
            while self._queue and self._running < self._max_concurrent:
                task_id = self._queue.pop(0)
                task = self._tasks.get(task_id)
                if task is None:
                    continue
                if task.cancel_event.is_set():
                    to_cancel.append(task)
                    continue
                self._running += 1
                to_start.append(task)
        for task in to_cancel:
            self._finish(task, "cancelled")
        for task in to_start:
            self._start_thread(task)

    def _start_thread(self, task: _TaskState) -> None:
        with self._lock:
            image_threads = self._image_threads
            image_format = self._image_format
        spec = DownloadSpec(
            album_id=task.album_id,
            photo_ids=list(task.photo_ids),
            download_dir=task.output_dir,
            output_format=task.output_format,
            image_threads=image_threads,
            image_format=image_format,
            merge=task.merge,
        )
        thread = threading.Thread(target=self._run, args=(task, spec), daemon=True)
        thread.start()

    def _run(self, task: _TaskState, spec: DownloadSpec) -> None:
        task.mark_running()
        self._persist(task)
        sink = ProgressSink(task)
        try:
            self._runner(spec, sink, task.cancel_event)
        except DownloadCancelled:
            self._finish(task, "cancelled")
        except Exception as exc:  # noqa: BLE001 - 作为任务错误暴露给客户端
            self._finish(task, "failed", str(exc))
        else:
            self._finish(task, "completed")
        finally:
            # 释放槽位，让任何等待中的任务可以接手。
            with self._lock:
                if self._running > 0:
                    self._running -= 1
            self._pump()

    def _finish(self, task: _TaskState, status: str, error: str = "") -> None:
        with task.lock:
            # 在干净完成之后才到达的取消请求，不应覆盖已成功的状态。
            if status == "completed" and task.cancel_event.is_set():
                status = "cancelled"
            task.status = status
            task.error = error
            task.finished_at = time.time()
        self._persist(task)

    def get_task(self, task_id: str) -> DownloadTaskResponse:
        with self._lock:
            task = self._tasks.get(task_id)
        if task is not None:
            return task.snapshot()
        if self._store is not None:
            stored = self._store.get(task_id)
            if stored is not None:
                return stored
        raise self._not_found(task_id)

    def list_tasks(self) -> list[DownloadTaskResponse]:
        # store 是排序和历史记录的唯一可信来源；在其之上叠加实时的内存快照，
        # 使进行中的任务能展示最新进度。
        with self._lock:
            live = {tid: state.snapshot() for tid, state in self._tasks.items()}
        if self._store is None:
            return list(live.values())
        result = []
        for stored in self._store.list_tasks():
            result.append(live.get(stored.task_id, stored))
        return result

    def cancel_task(self, task_id: str) -> DownloadTaskResponse:
        task = self._require_task(task_id)
        task.cancel_event.set()
        # 排队中（尚未占用槽位）的任务不会自己结束：运行中的任务靠下载线程在
        # 下一个 hook 处看到 cancel_event 后收尾，但还在 _queue 里等待的任务没有
        # 线程在跑。若不在此处理，它会停在 "queued" 直到某个运行中任务恰好释放
        # 槽位、_pump 才在出队时识别到取消——槽位占满时甚至永远不会发生。
        # 因此这里直接把仍在排队的任务移出队列并立即收尾。
        with self._lock:
            queued = task_id in self._queue
            if queued:
                self._queue.remove(task_id)
        if queued:
            self._finish(task, "cancelled")
        return task.snapshot()

    def retry_task(self, task_id: str) -> DownloadTaskResponse:
        # 复用同一个 task id：重试会重新执行原始请求，而 jmcomic 会跳过已下载的
        # 图片，因此这相当于原地续传。
        with self._lock:
            task = self._tasks.get(task_id)
            if task is None:
                stored = self._store.get(task_id) if self._store is not None else None
                if stored is None:
                    raise self._not_found(task_id)
                task = _TaskState(
                    stored.task_id,
                    stored.album_id,
                    stored.photo_ids,
                    stored.output_dir or self._download_dir,
                    stored.output_format or DEFAULT_OUTPUT_FORMAT,
                    stored.merge,
                )
                task.title = stored.title
                task.status = stored.status
                self._tasks[task_id] = task

        with task.lock:
            if task.status not in ("failed", "cancelled"):
                raise WorkerError(
                    code="task_not_retryable",
                    message="只有失败或已取消的任务可以重试。",
                    detail=f"{task_id} 当前状态为 {task.status}",
                    retryable=False,
                    status_code=409,
                )

        task.reset_for_retry()
        self._persist(task)
        self._enqueue(task_id)
        return task.snapshot()

    # 处于这些状态的任务已停止运行，可以安全删除。
    _TERMINAL_STATUSES = ("completed", "failed", "cancelled")

    def delete_task(self, task_id: str) -> None:
        # 正在运行或排队中的任务必须先取消才能删除，否则它的线程会继续写入一行
        # 我们刚刚删掉的记录。
        with self._lock:
            task = self._tasks.get(task_id)
            stored = self._store.get(task_id) if self._store is not None else None
            if task is None and stored is None:
                raise self._not_found(task_id)
            status = task.snapshot().status if task is not None else stored.status
            if status not in self._TERMINAL_STATUSES:
                raise WorkerError(
                    code="task_not_deletable",
                    message="正在进行的任务不能删除，请先取消。",
                    detail=f"{task_id} 当前状态为 {status}",
                    retryable=False,
                    status_code=409,
                )
            self._tasks.pop(task_id, None)
        if self._store is not None:
            self._store.delete(task_id)

    def clear_history(self) -> list[str]:
        # 删除所有处于终态的任务，进行中的下载保持不动。
        # 返回被删除的 id 列表，便于调用方报告清理了哪些任务。
        removed: list[str] = []
        with self._lock:
            live_terminal = {
                tid
                for tid, state in self._tasks.items()
                if state.snapshot().status in self._TERMINAL_STATUSES
            }
            stored_terminal = set()
            if self._store is not None:
                stored_terminal = {
                    task.task_id
                    for task in self._store.list_tasks()
                    if task.status in self._TERMINAL_STATUSES
                    and task.task_id not in self._tasks
                }
            target = live_terminal | stored_terminal
            for tid in target:
                self._tasks.pop(tid, None)
            removed = list(target)
        if self._store is not None:
            for tid in removed:
                self._store.delete(tid)
        return removed

    def _require_task(self, task_id: str) -> _TaskState:
        with self._lock:
            task = self._tasks.get(task_id)
        if task is None:
            raise self._not_found(task_id)
        return task

    def _not_found(self, task_id: str) -> WorkerError:
        return WorkerError(
            code="task_not_found",
            message="下载任务不存在。",
            detail=task_id,
            retryable=False,
            status_code=404,
        )