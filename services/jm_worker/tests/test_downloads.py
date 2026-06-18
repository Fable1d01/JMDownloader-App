import threading
import time
import unittest

from jm_worker.downloads import DownloadCancelled, DownloadManager
from jm_worker.errors import WorkerError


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
            sink.add_total(3)
            for _ in range(3):
                sink.image_done()

        manager = DownloadManager(runner=runner)
        task = manager.create_download("JM123")

        self.assertEqual(task.album_id, "123")
        self.assertTrue(
            _wait_for(lambda: manager.get_task(task.task_id).status == "completed")
        )
        done = manager.get_task(task.task_id)
        self.assertEqual(done.downloaded, 3)
        self.assertEqual(done.total, 3)
        self.assertEqual(done.error, "")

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


if __name__ == "__main__":
    unittest.main()