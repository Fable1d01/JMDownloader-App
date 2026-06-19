from __future__ import annotations

import sqlite3
import threading

from jm_worker.models import DownloadTaskResponse


_SCHEMA = """
CREATE TABLE IF NOT EXISTS download_tasks (
    seq         INTEGER PRIMARY KEY AUTOINCREMENT,
    task_id     TEXT NOT NULL UNIQUE,
    album_id    TEXT NOT NULL,
    photo_ids   TEXT NOT NULL,
    status      TEXT NOT NULL,
    downloaded  INTEGER NOT NULL,
    total       INTEGER NOT NULL,
    error       TEXT NOT NULL,
    title       TEXT NOT NULL,
    output_dir  TEXT NOT NULL,
    output_format TEXT NOT NULL DEFAULT 'images',
    started_at  REAL,
    finished_at REAL
)
"""

_COLUMNS = (
    "task_id",
    "album_id",
    "photo_ids",
    "status",
    "downloaded",
    "total",
    "error",
    "title",
    "output_dir",
    "output_format",
    "started_at",
    "finished_at",
)


def _row_to_response(row: sqlite3.Row) -> DownloadTaskResponse:
    return DownloadTaskResponse(
        task_id=row["task_id"],
        album_id=row["album_id"],
        photo_ids=row["photo_ids"].split(",") if row["photo_ids"] else [],
        status=row["status"],
        downloaded=row["downloaded"],
        total=row["total"],
        error=row["error"],
        title=row["title"],
        output_dir=row["output_dir"],
        output_format=row["output_format"],
        started_at=row["started_at"],
        finished_at=row["finished_at"],
    )


class TaskStore:
    """SQLite-backed persistence for download tasks.

    A single connection is shared across worker threads, guarded by a lock so
    writes from concurrent download threads are serialized.
    """

    def __init__(self, db_path: str) -> None:
        self._conn = sqlite3.connect(db_path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._lock = threading.Lock()
        with self._lock:
            self._conn.execute(_SCHEMA)
            self._conn.commit()

    def save(self, task: DownloadTaskResponse) -> None:
        values = {
            "task_id": task.task_id,
            "album_id": task.album_id,
            "photo_ids": ",".join(task.photo_ids),
            "status": task.status,
            "downloaded": task.downloaded,
            "total": task.total,
            "error": task.error,
            "title": task.title,
            "output_dir": task.output_dir,
            "output_format": task.output_format,
            "started_at": task.started_at,
            "finished_at": task.finished_at,
        }
        # Upsert on task_id: insert keeps the original seq, conflict updates
        # in place so an update never reorders the task in list_tasks().
        placeholders = ", ".join(f":{column}" for column in _COLUMNS)
        updates = ", ".join(f"{column}=excluded.{column}" for column in _COLUMNS if column != "task_id")
        sql = (
            f"INSERT INTO download_tasks ({', '.join(_COLUMNS)}) "
            f"VALUES ({placeholders}) "
            f"ON CONFLICT(task_id) DO UPDATE SET {updates}"
        )
        with self._lock:
            self._conn.execute(sql, values)
            self._conn.commit()

    def get(self, task_id: str) -> DownloadTaskResponse | None:
        with self._lock:
            row = self._conn.execute(
                "SELECT * FROM download_tasks WHERE task_id = ?", (task_id,)
            ).fetchone()
        return _row_to_response(row) if row is not None else None

    def list_tasks(self) -> list[DownloadTaskResponse]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM download_tasks ORDER BY seq DESC"
            ).fetchall()
        return [_row_to_response(row) for row in rows]

    def delete(self, task_id: str) -> None:
        with self._lock:
            self._conn.execute(
                "DELETE FROM download_tasks WHERE task_id = ?", (task_id,)
            )
            self._conn.commit()

    def close(self) -> None:
        with self._lock:
            self._conn.close()
