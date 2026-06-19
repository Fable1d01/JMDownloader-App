import os
import tempfile
import unittest

from jm_worker.models import DownloadTaskResponse
from jm_worker.task_store import TaskStore


def _task(task_id, status="queued", downloaded=0, total=0, title="", error=""):
    return DownloadTaskResponse(
        task_id=task_id,
        album_id="123",
        photo_ids=[],
        status=status,
        downloaded=downloaded,
        total=total,
        error=error,
        title=title,
        output_dir="/tmp/jm-out",
        started_at=None,
        finished_at=None,
    )


class TaskStoreTest(unittest.TestCase):
    def setUp(self):
        fd, self.db_path = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.store = TaskStore(self.db_path)

    def tearDown(self):
        self.store.close()
        os.remove(self.db_path)

    def test_save_and_get(self):
        self.store.save(_task("task-1", title="本子A"))

        loaded = self.store.get("task-1")
        self.assertIsNotNone(loaded)
        self.assertEqual(loaded.task_id, "task-1")
        self.assertEqual(loaded.album_id, "123")
        self.assertEqual(loaded.status, "queued")
        self.assertEqual(loaded.title, "本子A")
        self.assertEqual(loaded.output_dir, "/tmp/jm-out")

    def test_get_missing_returns_none(self):
        self.assertIsNone(self.store.get("task-404"))

    def test_save_updates_existing_task(self):
        self.store.save(_task("task-1", status="queued"))
        self.store.save(_task("task-1", status="completed", downloaded=5, total=5))

        loaded = self.store.get("task-1")
        self.assertEqual(loaded.status, "completed")
        self.assertEqual(loaded.downloaded, 5)
        self.assertEqual(loaded.total, 5)

    def test_list_orders_newest_first(self):
        self.store.save(_task("task-1"))
        self.store.save(_task("task-2"))
        self.store.save(_task("task-3"))

        tasks = self.store.list_tasks()
        self.assertEqual([t.task_id for t in tasks], ["task-3", "task-2", "task-1"])

    def test_update_preserves_creation_order(self):
        self.store.save(_task("task-1"))
        self.store.save(_task("task-2"))
        # Updating task-1 must not move it ahead of task-2.
        self.store.save(_task("task-1", status="completed"))

        tasks = self.store.list_tasks()
        self.assertEqual([t.task_id for t in tasks], ["task-2", "task-1"])

    def test_delete_removes_task(self):
        self.store.save(_task("task-1"))
        self.store.save(_task("task-2"))

        self.store.delete("task-1")

        self.assertIsNone(self.store.get("task-1"))
        self.assertEqual([t.task_id for t in self.store.list_tasks()], ["task-2"])

    def test_delete_missing_is_noop(self):
        self.store.save(_task("task-1"))

        self.store.delete("task-404")

        self.assertIsNotNone(self.store.get("task-1"))

    def test_persists_across_reopen(self):
        self.store.save(_task("task-1", status="completed", title="持久本子"))
        self.store.close()

        reopened = TaskStore(self.db_path)
        loaded = reopened.get("task-1")
        reopened.close()

        self.assertEqual(loaded.status, "completed")
        self.assertEqual(loaded.title, "持久本子")


if __name__ == "__main__":
    unittest.main()
