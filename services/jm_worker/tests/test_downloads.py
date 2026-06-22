import os
import tempfile
import threading
import time
import unittest

from jm_worker.downloads import (
    DEFAULT_OUTPUT_FORMAT,
    DownloadCancelled,
    DownloadManager,
    _TaskState,
    _apply_output_format,
    normalize_image_format,
)
from jm_worker.errors import WorkerError
from jm_worker.task_store import TaskStore


def _wait_for(predicate, timeout=2.0):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return True
        time.sleep(0.01)
    return False


class DownloadManagerTest(unittest.TestCase):
    def test_create_download_runs_and_reports_progress(self):
        def runner(spec, sink, cancel_event):
            sink.set_title("测试本子")
            sink.add_total(3)
            for _ in range(3):
                sink.image_done()

        manager = DownloadManager(download_dir="/tmp/jm-out", runner=runner)
        task = manager.create_download("JM123")

        self.assertEqual(task.album_id, "123")
        self.assertTrue(
            _wait_for(lambda: manager.get_task(task.task_id).status == "completed")
        )
        done = manager.get_task(task.task_id)
        self.assertEqual(done.downloaded, 3)
        self.assertEqual(done.total, 3)
        self.assertEqual(done.error, "")
        self.assertEqual(done.title, "测试本子")
        self.assertTrue(done.output_dir.endswith("jm-out"))
        self.assertIsNotNone(done.started_at)
        self.assertIsNotNone(done.finished_at)
        self.assertGreaterEqual(done.finished_at, done.started_at)

    def test_task_state_initial_status_is_queued(self):
        task = _TaskState("task-1", "123", [], "/tmp/jm-out")
        snapshot = task.snapshot()

        self.assertEqual(snapshot.status, "queued")
        self.assertIsNone(snapshot.started_at)
        self.assertIsNone(snapshot.finished_at)
        self.assertEqual(snapshot.output_dir, "/tmp/jm-out")

        task.mark_running()
        self.assertEqual(task.snapshot().status, "running")
        self.assertIsNotNone(task.snapshot().started_at)

    def test_task_starts_queued_then_runs(self):
        release = threading.Event()
        started = threading.Event()

        def runner(spec, sink, cancel_event):
            started.set()
            release.wait(timeout=2)

        manager = DownloadManager(runner=runner)
        task = manager.create_download("123")

        # 等到 runner 线程开始执行，此时它必须上报 running 状态。
        self.assertTrue(started.wait(timeout=2))
        self.assertTrue(
            _wait_for(lambda: manager.get_task(task.task_id).status == "running")
        )
        release.set()
        self.assertTrue(
            _wait_for(lambda: manager.get_task(task.task_id).status == "completed")
        )

    def test_failed_download_records_error(self):
        def runner(spec, sink, cancel_event):
            raise RuntimeError("boom")

        manager = DownloadManager(runner=runner)
        task = manager.create_download("123")

        self.assertTrue(
            _wait_for(lambda: manager.get_task(task.task_id).status == "failed")
        )
        self.assertIn("boom", manager.get_task(task.task_id).error)

    def test_cancel_stops_download(self):
        started = threading.Event()

        def runner(spec, sink, cancel_event):
            started.set()
            while not cancel_event.is_set():
                time.sleep(0.01)
            raise DownloadCancelled()

        manager = DownloadManager(runner=runner)
        task = manager.create_download("123")

        self.assertTrue(started.wait(timeout=2))
        manager.cancel_task(task.task_id)
        self.assertTrue(
            _wait_for(lambda: manager.get_task(task.task_id).status == "cancelled")
        )

    def test_photo_ids_are_normalized(self):
        captured = {}

        def runner(spec, sink, cancel_event):
            captured["album_id"] = spec.album_id
            captured["photo_ids"] = spec.photo_ids

        manager = DownloadManager(runner=runner)
        manager.create_download("JM123", ["photo 456", "789"])

        self.assertTrue(_wait_for(lambda: "photo_ids" in captured))
        self.assertEqual(captured["album_id"], "123")
        self.assertEqual(captured["photo_ids"], ["456", "789"])

    def test_get_unknown_task_raises(self):
        manager = DownloadManager(runner=lambda *a: None)

        with self.assertRaises(WorkerError) as raised:
            manager.get_task("task-404")

        self.assertEqual(raised.exception.status_code, 404)

    def test_concurrency_cap_queues_extra_tasks(self):
        # 每个任务都在以 album id 为键的独立 gate 上阻塞，这样第二个任务可以
        # 在 "running" 状态停留足够长的时间供观察，而不会在第一个任务释放槽位的
        # 瞬间就竞速跑到完成。
        gates = {album: threading.Event() for album in ("111", "222")}

        def runner(spec, sink, cancel_event):
            gates[spec.album_id].wait(timeout=2)

        manager = DownloadManager(runner=runner, max_concurrent=1)
        first = manager.create_download("111")
        second = manager.create_download("222")

        # 只有一个槽位：第一个任务运行，第二个任务在队列中等待。
        self.assertTrue(
            _wait_for(lambda: manager.get_task(first.task_id).status == "running")
        )
        self.assertEqual(manager.get_task(second.task_id).status, "queued")

        # 释放第一个任务腾出槽位，第二个任务随即开始运行。
        gates["111"].set()
        self.assertTrue(
            _wait_for(lambda: manager.get_task(second.task_id).status == "running")
        )
        gates["222"].set()

    def test_image_threads_passed_to_runner(self):
        captured = {}

        def runner(spec, sink, cancel_event):
            captured["threads"] = spec.image_threads

        manager = DownloadManager(runner=runner, image_threads=12)
        manager.create_download("123")

        self.assertTrue(_wait_for(lambda: "threads" in captured))
        self.assertEqual(captured["threads"], 12)

    def test_image_format_passed_to_runner(self):
        captured = {}

        def runner(spec, sink, cancel_event):
            captured["format"] = spec.image_format

        manager = DownloadManager(runner=runner, image_format="jpg")
        manager.create_download("123")

        self.assertTrue(_wait_for(lambda: "format" in captured))
        self.assertEqual(captured["format"], "jpg")

    def test_image_format_defaults_to_png(self):
        captured = {}

        def runner(spec, sink, cancel_event):
            captured["format"] = spec.image_format

        manager = DownloadManager(runner=runner)
        manager.create_download("123")

        self.assertTrue(_wait_for(lambda: "format" in captured))
        self.assertEqual(captured["format"], "png")

    def test_cancel_queued_task_finishes_without_running(self):
        release = threading.Event()

        def runner(spec, sink, cancel_event):
            release.wait(timeout=2)

        manager = DownloadManager(runner=runner, max_concurrent=1)
        running = manager.create_download("111")
        queued = manager.create_download("222")
        self.assertTrue(
            _wait_for(lambda: manager.get_task(running.task_id).status == "running")
        )
        self.assertEqual(manager.get_task(queued.task_id).status, "queued")

        # 取消一个仍在排队的任务必须将其置为 "cancelled"，且全程不调用 runner、
        # 也不占用繁忙槽位。
        manager.cancel_task(queued.task_id)
        release.set()
        self.assertTrue(
            _wait_for(lambda: manager.get_task(queued.task_id).status == "cancelled")
        )

    def test_cancel_queued_task_takes_effect_without_a_later_pump(self):
        # 回归用例：取消一个排队中的任务必须“立即”生效，而不是等到某个运行中
        # 的任务恰好结束、触发下一次 _pump 才被收尾。槽位被一个永不结束的任务
        # 占满，因此在测试期间不会有任何 pump 发生；被取消的排队任务仍必须收尾。
        block_forever = threading.Event()

        def runner(spec, sink, cancel_event):
            block_forever.wait(timeout=2)

        manager = DownloadManager(runner=runner, max_concurrent=1)
        running = manager.create_download("111")
        queued = manager.create_download("222")
        self.assertTrue(
            _wait_for(lambda: manager.get_task(running.task_id).status == "running")
        )
        self.assertEqual(manager.get_task(queued.task_id).status, "queued")

        # 不释放运行中的任务（不触发后续 pump），直接取消排队任务。
        result = manager.cancel_task(queued.task_id)
        self.assertEqual(result.status, "cancelled")
        self.assertEqual(manager.get_task(queued.task_id).status, "cancelled")
        # 运行中的任务不受影响，仍占用槽位。
        self.assertEqual(manager.get_task(running.task_id).status, "running")
        block_forever.set()


class _FakeOption:
    """在输出格式映射测试中替代 JmOption.plugins。"""

    def __init__(self):
        self.plugins = {}


class OutputFormatTest(unittest.TestCase):
    def test_images_adds_no_plugin(self):
        option = _FakeOption()
        _apply_output_format(option, "images", output_dir="/out")
        self.assertEqual(option.plugins, {})

    def test_pdf_registers_img2pdf_on_after_photo(self):
        # 始终挂在 after_photo 上：整本下载会按章节各生成一个 PDF，而不是
        # 合并成单个文件。
        option = _FakeOption()
        _apply_output_format(option, "pdf", output_dir="/out")
        self.assertEqual(
            option.plugins["after_photo"],
            [{
                "plugin": "img2pdf",
                "safe": False,
                "valid": "raise",
                "kwargs": {"pdf_dir": "/out"},
            }],
        )

    def test_zip_registers_zip_on_after_photo(self):
        option = _FakeOption()
        _apply_output_format(option, "zip", output_dir="/out")
        self.assertEqual(
            option.plugins["after_photo"],
            [{
                "plugin": "zip",
                "safe": False,
                "valid": "raise",
                "kwargs": {"zip_dir": "/out"},
            }],
        )

    def test_apply_appends_to_existing_plugins(self):
        option = _FakeOption()
        option.plugins["after_photo"] = [{"plugin": "other"}]
        _apply_output_format(option, "pdf", output_dir="/out")
        self.assertEqual(
            option.plugins["after_photo"],
            [
                {"plugin": "other"},
                {
                    "plugin": "img2pdf",
                    "safe": False,
                    "valid": "raise",
                    "kwargs": {"pdf_dir": "/out"},
                },
            ],
        )

    def test_merge_pdf_registers_img2pdf_on_after_album_with_album_rule(self):
        # merge=True 时在 after_album 阶段打包，此时 photo 为 None；必须告诉插件
        # 按 album id（"Aid"）命名，而不是用它默认的 photo 命名方式。
        option = _FakeOption()
        _apply_output_format(option, "pdf", output_dir="/out", merge=True)
        self.assertEqual(
            option.plugins["after_album"],
            [{
                "plugin": "img2pdf",
                "safe": False,
                "valid": "raise",
                "kwargs": {"pdf_dir": "/out", "filename_rule": "Aid"},
            }],
        )
        self.assertNotIn("after_photo", option.plugins)

    def test_merge_zip_registers_zip_on_after_album_with_album_rule(self):
        option = _FakeOption()
        _apply_output_format(option, "zip", output_dir="/out", merge=True)
        self.assertEqual(
            option.plugins["after_album"],
            [{
                "plugin": "zip",
                "safe": False,
                "valid": "raise",
                "kwargs": {"zip_dir": "/out", "filename_rule": "Atitle"},
            }],
        )

    def test_create_download_carries_output_format(self):
        captured = {}

        def runner(spec, sink, cancel_event):
            captured["format"] = spec.output_format

        manager = DownloadManager(runner=runner)
        task = manager.create_download("123", output_format="pdf")

        self.assertEqual(task.output_format, "pdf")
        self.assertTrue(_wait_for(lambda: captured.get("format") == "pdf"))

    def test_create_download_defaults_to_images(self):
        manager = DownloadManager(runner=lambda *a: None)
        task = manager.create_download("123")
        self.assertEqual(task.output_format, DEFAULT_OUTPUT_FORMAT)

    def test_invalid_output_format_rejected(self):
        manager = DownloadManager(runner=lambda *a: None)
        with self.assertRaises(WorkerError) as raised:
            manager.create_download("123", output_format="cbz")
        self.assertEqual(raised.exception.status_code, 400)
        self.assertEqual(raised.exception.code, "invalid_output_format")

    def test_create_download_carries_explicit_merge(self):
        captured = {}

        def runner(spec, sink, cancel_event):
            captured["merge"] = spec.merge

        manager = DownloadManager(runner=runner)
        task = manager.create_download("123", merge=True)

        self.assertTrue(task.merge)
        self.assertTrue(_wait_for(lambda: captured.get("merge") is True))

    def test_create_download_uses_manager_default_merge(self):
        captured = {}

        def runner(spec, sink, cancel_event):
            captured["merge"] = spec.merge

        # 任务没有单独指定 merge 标志：以 manager 配置的默认值为准。
        manager = DownloadManager(runner=runner, default_merge=True)
        task = manager.create_download("123")

        self.assertTrue(task.merge)
        self.assertTrue(_wait_for(lambda: captured.get("merge") is True))

    def test_create_download_defaults_merge_off(self):
        manager = DownloadManager(runner=lambda *a: None)
        task = manager.create_download("123")
        self.assertFalse(task.merge)


class NormalizeImageFormatTest(unittest.TestCase):
    def test_known_formats_pass_through(self):
        self.assertEqual(normalize_image_format("png"), "png")
        self.assertEqual(normalize_image_format("jpg"), "jpg")
        self.assertEqual(normalize_image_format("webp"), "webp")

    def test_strips_leading_dot_and_lowercases(self):
        self.assertEqual(normalize_image_format(".PNG"), "png")

    def test_jpeg_alias_maps_to_jpg(self):
        self.assertEqual(normalize_image_format("jpeg"), "jpg")

    def test_unknown_and_empty_fall_back_to_png(self):
        self.assertEqual(normalize_image_format("tiff"), "png")
        self.assertEqual(normalize_image_format(""), "png")
        self.assertEqual(normalize_image_format(None), "png")


class DownloadManagerPersistenceTest(unittest.TestCase):
    def setUp(self):
        fd, self.db_path = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self._stores = []

    def tearDown(self):
        for store in self._stores:
            store.close()
        os.remove(self.db_path)

    def _store(self):
        store = TaskStore(self.db_path)
        self._stores.append(store)
        return store

    def _manager(self, runner):
        return DownloadManager(runner=runner, store=self._store())

    def test_completed_task_persists(self):
        def runner(spec, sink, cancel_event):
            sink.set_title("持久本子")
            sink.add_total(2)
            sink.image_done()
            sink.image_done()

        manager = self._manager(runner)
        task = manager.create_download("123")
        self.assertTrue(
            _wait_for(lambda: manager.get_task(task.task_id).status == "completed")
        )

        # 用一个全新的 manager 重新打开（模拟 worker 重启）。
        reopened = DownloadManager(runner=runner, store=self._store())
        restored = reopened.get_task(task.task_id)
        self.assertEqual(restored.status, "completed")
        self.assertEqual(restored.title, "持久本子")
        self.assertEqual(restored.downloaded, 2)

    def test_list_tasks_newest_first_after_restart(self):
        manager = self._manager(lambda *a: None)
        first = manager.create_download("111")
        second = manager.create_download("222")
        self.assertTrue(
            _wait_for(lambda: manager.get_task(second.task_id).status == "completed")
        )

        reopened = DownloadManager(runner=lambda *a: None, store=self._store())
        listed = [t.task_id for t in reopened.list_tasks()]
        self.assertEqual(listed, [second.task_id, first.task_id])

    def test_counter_continues_after_restart(self):
        manager = self._manager(lambda *a: None)
        manager.create_download("111")
        manager.create_download("222")

        reopened = DownloadManager(runner=lambda *a: None, store=self._store())
        third = reopened.create_download("333")
        # 不能与重启前的 task-1 / task-2 冲突。
        self.assertEqual(third.task_id, "task-3")

    def test_retry_reruns_failed_task(self):
        attempts = {"n": 0}

        def runner(spec, sink, cancel_event):
            attempts["n"] += 1
            if attempts["n"] == 1:
                raise RuntimeError("first attempt fails")
            sink.add_total(1)
            sink.image_done()

        manager = self._manager(runner)
        task = manager.create_download("123")
        self.assertTrue(
            _wait_for(lambda: manager.get_task(task.task_id).status == "failed")
        )

        retried = manager.retry_task(task.task_id)
        self.assertEqual(retried.task_id, task.task_id)
        self.assertTrue(
            _wait_for(lambda: manager.get_task(task.task_id).status == "completed")
        )
        done = manager.get_task(task.task_id)
        self.assertEqual(done.error, "")
        self.assertEqual(done.downloaded, 1)

    def test_retry_rejects_completed_task(self):
        manager = self._manager(lambda *a: None)
        task = manager.create_download("123")
        self.assertTrue(
            _wait_for(lambda: manager.get_task(task.task_id).status == "completed")
        )

        with self.assertRaises(WorkerError) as raised:
            manager.retry_task(task.task_id)
        self.assertEqual(raised.exception.status_code, 409)

    def test_retry_after_restart_uses_stored_task(self):
        manager = self._manager(lambda spec, sink, ce: (_ for _ in ()).throw(RuntimeError("x")))
        task = manager.create_download("123")
        self.assertTrue(
            _wait_for(lambda: manager.get_task(task.task_id).status == "failed")
        )

        reopened = DownloadManager(runner=lambda *a: None, store=self._store())
        retried = reopened.retry_task(task.task_id)
        self.assertEqual(retried.task_id, task.task_id)
        self.assertTrue(
            _wait_for(lambda: reopened.get_task(task.task_id).status == "completed")
        )

    def test_retry_unknown_task_raises_404(self):
        manager = self._manager(lambda *a: None)
        with self.assertRaises(WorkerError) as raised:
            manager.retry_task("task-404")
        self.assertEqual(raised.exception.status_code, 404)

    def test_delete_removes_completed_task(self):
        manager = self._manager(lambda *a: None)
        task = manager.create_download("123")
        self.assertTrue(
            _wait_for(lambda: manager.get_task(task.task_id).status == "completed")
        )

        manager.delete_task(task.task_id)

        with self.assertRaises(WorkerError) as raised:
            manager.get_task(task.task_id)
        self.assertEqual(raised.exception.status_code, 404)
        self.assertIsNone(self._stores[-1].get(task.task_id))

    def test_delete_rejects_running_task(self):
        release = threading.Event()

        def runner(spec, sink, cancel_event):
            release.wait(timeout=2)

        manager = self._manager(runner)
        task = manager.create_download("123")
        self.assertTrue(
            _wait_for(lambda: manager.get_task(task.task_id).status == "running")
        )

        with self.assertRaises(WorkerError) as raised:
            manager.delete_task(task.task_id)
        self.assertEqual(raised.exception.status_code, 409)
        release.set()

    def test_delete_unknown_task_raises_404(self):
        manager = self._manager(lambda *a: None)
        with self.assertRaises(WorkerError) as raised:
            manager.delete_task("task-404")
        self.assertEqual(raised.exception.status_code, 404)

    def test_clear_history_removes_only_terminal_tasks(self):
        release = threading.Event()

        def runner(spec, sink, cancel_event):
            # album 为 999 的任务会阻塞；其他任务立即完成。
            if spec.album_id == "999":
                release.wait(timeout=2)

        manager = self._manager(runner)
        done = manager.create_download("111")
        self.assertTrue(
            _wait_for(lambda: manager.get_task(done.task_id).status == "completed")
        )
        running = manager.create_download("999")
        self.assertTrue(
            _wait_for(lambda: manager.get_task(running.task_id).status == "running")
        )

        removed = manager.clear_history()

        self.assertIn(done.task_id, removed)
        self.assertNotIn(running.task_id, removed)
        self.assertEqual(manager.get_task(running.task_id).status, "running")
        with self.assertRaises(WorkerError):
            manager.get_task(done.task_id)
        release.set()


if __name__ == "__main__":
    unittest.main()