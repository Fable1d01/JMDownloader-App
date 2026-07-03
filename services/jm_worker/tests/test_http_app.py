import json
import threading
import unittest
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from jm_worker.errors import WorkerError
from jm_worker.http_app import create_server
from jm_worker.models import (
    AlbumDetailResponse,
    DownloadTaskResponse,
    FavoriteFolderResponse,
    FavoritesResponse,
    SearchResponse,
    SearchResultItem,
)


class FakeService:
    def __init__(self):
        self.searched = None

    def get_album_detail(self, album_id):
        return AlbumDetailResponse(
            album_id=album_id,
            title="测试标题",
            url=f"https://18comic.vip/album/{album_id}/",
            cover_url=f"https://cdn-msp.18comic.vip/media/albums/{album_id}_3x4.jpg",
            authors=[],
            tags=[],
            description="",
            pub_date="",
            update_date="",
            page_count=1,
            episodes=[],
        )

    def search(self, query, page=1, search_type="site"):
        self.searched = (query, page, search_type)
        return SearchResponse(
            query=query,
            page=page,
            total=1,
            page_count=1,
            results=[
                SearchResultItem(
                    album_id="123",
                    title="搜索结果",
                    cover_url="https://cdn-msp.18comic.vip/media/albums/123_3x4.jpg",
                    tags=["全彩"],
                )
            ],
        )


class FakeSettingsService:
    def __init__(self):
        self.settings = {"download_dir": "/tmp/jm-out", "default_output_format": "images"}
        self.updated = None

    def get_settings(self):
        return dict(self.settings)

    def update_settings(self, payload):
        self.updated = payload
        self.settings.update(payload)
        return dict(self.settings)


class FakeAuthService:
    def __init__(self):
        self.logged_in = False
        self.username = ""
        self.login_args = None
        self.favorites_args = None

    def status(self):
        return {"logged_in": self.logged_in, "username": self.username}

    def login(self, username, password):
        if not password:
            raise WorkerError(
                code="login_failed",
                message="登录失败，请检查用户名和密码。",
                status_code=401,
            )
        self.login_args = (username, password)
        self.logged_in = True
        self.username = username
        return self.status()

    def logout(self):
        self.logged_in = False
        self.username = ""
        return self.status()

    def favorites(self, page=1, folder_id="0"):
        self.favorites_args = (page, folder_id)
        return FavoritesResponse(
            page=int(page),
            total=1,
            page_count=1,
            folders=[FavoriteFolderResponse(folder_id="0", name="全部")],
            results=[
                SearchResultItem(
                    album_id="123",
                    title="收藏的本子",
                    cover_url="https://cdn-msp.18comic.vip/media/albums/123_3x4.jpg",
                    tags=[],
                )
            ],
        )


class FakeDownloadManager:
    def __init__(self):
        self.created = None
        self.cancelled = None
        self.retried = None
        self.deleted = None
        self.cleared = False

    def _task(self, status):
        return DownloadTaskResponse(
            task_id="task-1",
            album_id="123",
            photo_ids=[],
            status=status,
            downloaded=0,
            total=10,
            error="",
        )

    def create_download(
        self, raw_album_id, photo_ids=None, output_format="images", merge=None
    ):
        self.created = (raw_album_id, list(photo_ids or []), output_format, merge)
        return self._task("running")

    def get_task(self, task_id):
        return self._task("running")

    def list_tasks(self):
        return [self._task("running"), self._task("completed")]

    def cancel_task(self, task_id):
        self.cancelled = task_id
        return self._task("cancelled")

    def retry_task(self, task_id):
        self.retried = task_id
        return self._task("queued")

    def delete_task(self, task_id):
        self.deleted = task_id

    def clear_history(self):
        self.cleared = True
        return ["task-1", "task-2"]


class HttpAppTest(unittest.TestCase):
    def setUp(self):
        self.manager = FakeDownloadManager()
        self.service = FakeService()
        self.settings_service = FakeSettingsService()
        self.auth_service = FakeAuthService()
        self.server = create_server(
            "127.0.0.1",
            0,
            self.service,
            self.manager,
            self.settings_service,
            self.auth_service,
        )
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        host, port = self.server.server_address
        self.base_url = f"http://{host}:{port}"

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)

    def get_json(self, path):
        with urlopen(self.base_url + path, timeout=2) as response:
            return response.status, json.loads(response.read().decode("utf-8"))

    def post_json(self, path, body):
        request = Request(
            self.base_url + path,
            data=json.dumps(body).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urlopen(request, timeout=2) as response:
            return response.status, json.loads(response.read().decode("utf-8"))

    def put_json(self, path, body):
        request = Request(
            self.base_url + path,
            data=json.dumps(body).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="PUT",
        )
        with urlopen(request, timeout=2) as response:
            return response.status, json.loads(response.read().decode("utf-8"))

    def delete_json(self, path):
        request = Request(self.base_url + path, method="DELETE")
        with urlopen(request, timeout=2) as response:
            return response.status, json.loads(response.read().decode("utf-8"))

    def test_health(self):
        status, body = self.get_json("/health")

        self.assertEqual(status, 200)
        self.assertEqual(body["status"], "ok")

    def test_album_detail(self):
        status, body = self.get_json("/albums/123")

        self.assertEqual(status, 200)
        self.assertEqual(body["album_id"], "123")
        self.assertEqual(body["title"], "测试标题")

    def test_search(self):
        status, body = self.get_json("/search?query=%E5%85%A8%E5%BD%A9&page=2")

        self.assertEqual(status, 200)
        self.assertEqual(self.service.searched, ("全彩", 2, "site"))
        self.assertEqual(body["total"], 1)
        self.assertEqual(body["results"][0]["album_id"], "123")
        self.assertEqual(body["results"][0]["tags"], ["全彩"])

    def test_search_passes_type(self):
        status, _ = self.get_json("/search?query=test&type=author")

        self.assertEqual(status, 200)
        self.assertEqual(self.service.searched, ("test", 1, "author"))

    def test_search_defaults_page_to_one(self):
        status, _ = self.get_json("/search?query=test")

        self.assertEqual(status, 200)
        self.assertEqual(self.service.searched, ("test", 1, "site"))

    def test_get_settings(self):
        status, body = self.get_json("/settings")

        self.assertEqual(status, 200)
        self.assertEqual(body["download_dir"], "/tmp/jm-out")
        self.assertEqual(body["default_output_format"], "images")

    def test_put_settings(self):
        status, body = self.put_json(
            "/settings", {"download_dir": "/new/dir", "default_output_format": "pdf"}
        )

        self.assertEqual(status, 200)
        self.assertEqual(
            self.settings_service.updated,
            {"download_dir": "/new/dir", "default_output_format": "pdf"},
        )
        self.assertEqual(body["download_dir"], "/new/dir")
        self.assertEqual(body["default_output_format"], "pdf")

    def test_auth_status(self):
        status, body = self.get_json("/auth/status")

        self.assertEqual(status, 200)
        self.assertEqual(body, {"logged_in": False, "username": ""})

    def test_auth_login(self):
        status, body = self.post_json(
            "/auth/login", {"username": "alice", "password": "secret"}
        )

        self.assertEqual(status, 200)
        self.assertEqual(self.auth_service.login_args, ("alice", "secret"))
        self.assertEqual(body, {"logged_in": True, "username": "alice"})

    def test_auth_login_failure_returns_error(self):
        request = Request(
            self.base_url + "/auth/login",
            data=json.dumps({"username": "alice", "password": ""}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with self.assertRaises(HTTPError) as raised:
            urlopen(request, timeout=2)

        self.assertEqual(raised.exception.code, 401)

    def test_auth_logout(self):
        self.post_json("/auth/login", {"username": "alice", "password": "secret"})

        status, body = self.post_json("/auth/logout", {})

        self.assertEqual(status, 200)
        self.assertEqual(body, {"logged_in": False, "username": ""})

    def test_favorites_passes_page_and_folder(self):
        status, body = self.get_json("/favorites?page=2&folder_id=7")

        self.assertEqual(status, 200)
        self.assertEqual(self.auth_service.favorites_args, ("2", "7"))
        self.assertEqual(body["results"][0]["album_id"], "123")
        self.assertEqual(body["folders"][0]["name"], "全部")

    def test_favorites_defaults(self):
        status, _ = self.get_json("/favorites")

        self.assertEqual(status, 200)
        self.assertEqual(self.auth_service.favorites_args, ("1", "0"))

    def test_not_found(self):
        with self.assertRaises(HTTPError) as raised:
            urlopen(self.base_url + "/missing", timeout=2)

        self.assertEqual(raised.exception.code, 404)

    def test_create_download(self):
        status, body = self.post_json("/downloads", {"album_id": "JM123", "photo_ids": ["1"]})

        self.assertEqual(status, 201)
        self.assertEqual(body["task_id"], "task-1")
        self.assertEqual(body["status"], "running")
        self.assertEqual(self.manager.created, ("JM123", ["1"], "images", None))

    def test_create_download_passes_output_format(self):
        status, _ = self.post_json(
            "/downloads", {"album_id": "123", "output": "pdf"}
        )

        self.assertEqual(status, 201)
        self.assertEqual(self.manager.created, ("123", [], "pdf", None))

    def test_get_download(self):
        status, body = self.get_json("/downloads/task-1")

        self.assertEqual(status, 200)
        self.assertEqual(body["task_id"], "task-1")

    def test_list_downloads(self):
        status, body = self.get_json("/downloads")

        self.assertEqual(status, 200)
        self.assertEqual(len(body["tasks"]), 2)
        self.assertEqual(body["tasks"][0]["task_id"], "task-1")

    def test_cancel_download(self):
        status, body = self.post_json("/downloads/task-1/cancel", {})

        self.assertEqual(status, 200)
        self.assertEqual(body["status"], "cancelled")
        self.assertEqual(self.manager.cancelled, "task-1")

    def test_retry_download(self):
        status, body = self.post_json("/downloads/task-1/retry", {})

        self.assertEqual(status, 200)
        self.assertEqual(body["status"], "queued")
        self.assertEqual(self.manager.retried, "task-1")

    def test_delete_download(self):
        status, body = self.delete_json("/downloads/task-1")

        self.assertEqual(status, 200)
        self.assertEqual(self.manager.deleted, "task-1")
        self.assertEqual(body["task_id"], "task-1")
        self.assertTrue(body["deleted"])

    def test_clear_history(self):
        status, body = self.delete_json("/downloads")

        self.assertEqual(status, 200)
        self.assertTrue(self.manager.cleared)
        self.assertEqual(body["removed"], ["task-1", "task-2"])

    def test_invalid_download_body(self):
        request = Request(
            self.base_url + "/downloads",
            data=b"not-json",
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with self.assertRaises(HTTPError) as raised:
            urlopen(request, timeout=2)

        self.assertEqual(raised.exception.code, 400)


if __name__ == "__main__":
    unittest.main()
