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

# Output formats the worker knows how to produce. "images" is the plain
# directory of downloaded images; the others map to jmcomic plugins.
OUTPUT_FORMATS = ("images", "pdf", "zip")
DEFAULT_OUTPUT_FORMAT = "images"

# How many download tasks may run at once. Extra tasks stay "queued" until a
# slot frees. 1..10 keeps the bound sane for a desktop app.
DEFAULT_MAX_CONCURRENT = 3
MIN_MAX_CONCURRENT = 1
MAX_MAX_CONCURRENT = 10

# Parallel image downloads inside a single task. This is the closest jmcomic
# offers to a "speed" control: higher = faster but heavier on bandwidth/CPU.
# Mirrors jmcomic's own default of 30.
DEFAULT_IMAGE_THREADS = 30
MIN_IMAGE_THREADS = 1
MAX_IMAGE_THREADS = 50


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
    """Raised inside jmcomic hooks to abort an in-progress download."""


@dataclass(frozen=True)
class DownloadSpec:
    album_id: str
    photo_ids: list[str]
    download_dir: str
    output_format: str = DEFAULT_OUTPUT_FORMAT
    image_threads: int = DEFAULT_IMAGE_THREADS


class _TaskState:
    """Mutable, thread-safe state for a single download task."""

    def __init__(
        self,
        task_id: str,
        album_id: str,
        photo_ids: Sequence[str],
        output_dir: str,
        output_format: str = DEFAULT_OUTPUT_FORMAT,
    ) -> None:
        self.task_id = task_id
        self.album_id = album_id
        self.photo_ids = list(photo_ids)
        self.output_dir = output_dir
        self.output_format = output_format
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
                started_at=self.started_at,
                finished_at=self.finished_at,
            )


class ProgressSink:
    """Hooks report progress here; the manager owns the counters."""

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


def _build_progress_downloader(sink: ProgressSink, cancel_event: threading.Event, by_photo: bool):
    from jmcomic import JmDownloader

    class _ProgressDownloader(JmDownloader):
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

        def after_image(self, image, img_save_path):
            super().after_image(image, img_save_path)
            sink.image_done()

    return _ProgressDownloader


def _apply_output_format(option, output_format: str, by_photo: bool, output_dir: str) -> None:
    """Attach the jmcomic plugin that produces the requested output format.

    "images" leaves the plain image directory untouched; "pdf"/"zip" register
    the corresponding plugin on the hook group that matches the download scope.
    """
    plugin_key = {"pdf": "img2pdf", "zip": "zip"}.get(output_format)
    if plugin_key is None:
        return
    group = "after_photo" if by_photo else "after_album"
    existing = list(option.plugins.get(group, []))
    # The img2pdf/zip plugins default their output directory to os.getcwd(),
    # which would dump PDFs/ZIPs into the repo root instead of the download
    # folder. Pin the directory explicitly (img2pdf reads pdf_dir, zip reads
    # zip_dir) so the artefact lands next to its images under output_dir.
    dir_key = "pdf_dir" if plugin_key == "img2pdf" else "zip_dir"
    # jmcomic swallows plugin failures by default: a missing dependency or a
    # validation error is only logged, so the task would report success while
    # producing no PDF/ZIP. Force both gates open (safe=False re-raises in
    # call_all_plugin; valid="raise" raises on parameter validation) so a
    # broken plugin surfaces as a failed task instead of a silent no-op.
    existing.append({
        "plugin": plugin_key,
        "safe": False,
        "valid": "raise",
        "kwargs": {dir_key: output_dir},
    })
    option.plugins[group] = existing


def _default_download_runner(spec: DownloadSpec, sink: ProgressSink, cancel_event: threading.Event) -> None:
    import jmcomic

    option = jmcomic.JmOption.default()
    option.dir_rule.base_dir = spec.download_dir
    # The closest thing jmcomic has to a speed control: the number of images
    # fetched in parallel within a task. Higher = faster but heavier on
    # bandwidth/CPU. jmcomic reads this from download.threading.image.
    option.download.threading.image = spec.image_threads

    by_photo = bool(spec.photo_ids)
    _apply_output_format(option, spec.output_format, by_photo, spec.download_dir)
    downloader_cls = _build_progress_downloader(sink, cancel_event, by_photo)

    if by_photo:
        for photo_id in spec.photo_ids:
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
    ) -> None:
        self._download_dir = os.path.abspath(download_dir or DEFAULT_DOWNLOAD_DIR)
        self._runner = runner or _default_download_runner
        self._store = store
        self._tasks: dict[str, _TaskState] = {}
        self._lock = threading.Lock()
        self._counter = self._initial_counter()
        self._max_concurrent = clamp_max_concurrent(max_concurrent)
        self._image_threads = clamp_image_threads(image_threads)
        # FIFO of task ids waiting for a slot, plus the count of tasks currently
        # occupying one. The gate keeps at most _max_concurrent tasks running.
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

    def set_max_concurrent(self, value) -> None:
        # Raising the cap may free slots for queued tasks, so pump afterwards.
        with self._lock:
            self._max_concurrent = clamp_max_concurrent(value)
        self._pump()

    def set_image_threads(self, value) -> None:
        # New downloads pick up the change; in-flight tasks keep their threads.
        with self._lock:
            self._image_threads = clamp_image_threads(value)

    def set_download_dir(self, download_dir: str) -> None:
        # New downloads pick up the change immediately; tasks already created
        # keep the directory they were started with (stored on _TaskState).
        with self._lock:
            self._download_dir = os.path.abspath(download_dir)

    def _initial_counter(self) -> int:
        # Continue task numbering past anything already persisted so restarts
        # never reuse a task id.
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
        try:
            self._store.save(task.snapshot())
        except sqlite3.Error:
            # A store closing during worker shutdown must not crash a
            # late-finishing download thread.
            pass

    def create_download(
        self,
        raw_album_id: str,
        photo_ids: Sequence[str] | None = None,
        output_format: str = DEFAULT_OUTPUT_FORMAT,
    ) -> DownloadTaskResponse:
        album_id = normalize_album_id(raw_album_id)
        normalized_photos = [normalize_album_id(pid) for pid in (photo_ids or [])]
        output_format = self._validate_output_format(output_format)

        with self._lock:
            self._counter += 1
            task_id = f"task-{self._counter}"
            task = _TaskState(
                task_id, album_id, normalized_photos, self._download_dir, output_format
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
        # Append to the waiting queue and start as many tasks as the concurrency
        # cap allows. A task stays "queued" until a slot frees.
        with self._lock:
            self._queue.append(task_id)
        self._pump()

    def _pump(self) -> None:
        # Start queued tasks while slots remain. A task cancelled before it ever
        # ran is finished here without consuming a slot.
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
        spec = DownloadSpec(
            album_id=task.album_id,
            photo_ids=list(task.photo_ids),
            download_dir=task.output_dir,
            output_format=task.output_format,
            image_threads=image_threads,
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
        except Exception as exc:  # noqa: BLE001 - surfaced to the client as task error
            self._finish(task, "failed", str(exc))
        else:
            self._finish(task, "completed")
        finally:
            # Free the slot and let any waiting task take it.
            with self._lock:
                if self._running > 0:
                    self._running -= 1
            self._pump()

    def _finish(self, task: _TaskState, status: str, error: str = "") -> None:
        with task.lock:
            # A cancel that arrives after a clean finish should not override success.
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
        # Store is the source of truth for ordering and history; overlay live
        # in-memory snapshots so active tasks show fresh progress.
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
        return task.snapshot()

    def retry_task(self, task_id: str) -> DownloadTaskResponse:
        # Reuse the same task id: a retry re-runs the original request, and
        # jmcomic skips already-downloaded images, so this resumes in place.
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

    # Tasks in these states have stopped running and are safe to delete.
    _TERMINAL_STATUSES = ("completed", "failed", "cancelled")

    def delete_task(self, task_id: str) -> None:
        # A running or queued task must be cancelled before it can be removed,
        # otherwise its thread would keep writing a row we just deleted.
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
        # Remove every terminal task, leaving active downloads untouched.
        # Returns the ids removed so callers can report what was cleared.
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