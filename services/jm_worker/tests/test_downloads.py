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

        # Wait until the runner thread is in-flight, then it must report running.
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
        # Each task blocks on its own gate keyed by album id, so the second can
        # be held in "running" long enough to observe rather than racing to
        # completion the moment the first frees its slot.
        gates = {album: threading.Event() for album in ("111", "222")}

        def runner(spec, sink, cancel_event):
            gates[spec.album_id].wait(timeout=2)

        manager = DownloadManager(runner=runner, max_concurrent=1)
        first = manager.create_download("111")
        second = manager.create_download("222")

        # Only one slot: the first runs, the second waits in the queue.
        self.assertTrue(
            _wait_for(lambda: manager.get_task(first.task_id).status == "running")
        )
        self.assertEqual(manager.get_task(second.task_id).status, "queued")

        # Releasing the first frees the slot so the second starts running.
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

        # Cancelling a still-queued task must resolve it to "cancelled" without
        # ever invoking the runner or consuming the busy slot.
        manager.cancel_task(queued.task_id)
        release.set()
        self.assertTrue(
            _wait_for(lambda: manager.get_task(queued.task_id).status == "cancelled")
        )


class _FakeOption:
    """Stands in for JmOption.plugins for output-format mapping tests."""

    def __init__(self):
        self.plugins = {}


class OutputFormatTest(unittest.TestCase):
    def test_images_adds_no_plugin(self):
        option = _FakeOption()
        _apply_output_format(option, "images", by_photo=False, output_dir="/out")
        self.assertEqual(option.plugins, {})

    def test_pdf_registers_img2pdf_on_after_album(self):
        option = _FakeOption()
        _apply_output_format(option, "pdf", by_photo=False, output_dir="/out")
        self.assertEqual(
            option.plugins["after_album"],
            [{
                "plugin": "img2pdf",
                "safe": False,
                "valid": "raise",
                "kwargs": {"pdf_dir": "/out"},
            }],
        )

    def test_zip_registers_zip_on_after_photo_for_photo_scope(self):
        option = _FakeOption()
        _apply_output_format(option, "zip", by_photo=True, output_dir="/out")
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
        option.plugins["after_album"] = [{"plugin": "other"}]
        _apply_output_format(option, "pdf", by_photo=False, output_dir="/out")
        self.assertEqual(
            option.plugins["after_album"],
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

        # Reopen with a fresh manager (simulates a worker restart).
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
        # Must not collide with task-1 / task-2 from before the restart.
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
            # task with album 999 blocks; others complete immediately.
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