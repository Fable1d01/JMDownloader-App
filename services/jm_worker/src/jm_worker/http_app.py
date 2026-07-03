from __future__ import annotations

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, unquote, urlparse

from jm_worker.errors import WorkerError


class WorkerHttpServer(ThreadingHTTPServer):
    def __init__(
        self,
        server_address,
        request_handler_class,
        service,
        download_manager,
        settings_service=None,
        auth_service=None,
    ) -> None:
        super().__init__(server_address, request_handler_class)
        self.service = service
        self.download_manager = download_manager
        self.settings_service = settings_service
        self.auth_service = auth_service


class WorkerRequestHandler(BaseHTTPRequestHandler):
    server: WorkerHttpServer

    def log_message(self, format, *args) -> None:
        return

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path.rstrip("/") or "/"

        if path == "/health":
            self._send_json(200, {"status": "ok"})
            return

        if path.startswith("/albums/"):
            album_id = unquote(path.removeprefix("/albums/"))
            self._guard(lambda: self._send_json(
                200, self.server.service.get_album_detail(album_id).to_dict()
            ))
            return

        if path == "/search":
            params = parse_qs(parsed.query)
            query = params.get("query", [""])[0]
            search_type = params.get("type", ["site"])[0]
            try:
                page = int(params.get("page", ["1"])[0])
            except (TypeError, ValueError):
                page = 1
            self._guard(lambda: self._send_json(
                200,
                self.server.service.search(query, page, search_type).to_dict(),
            ))
            return

        if path == "/settings":
            self._guard(lambda: self._send_json(
                200, self.server.settings_service.get_settings()
            ))
            return

        if path == "/auth/status":
            self._guard(lambda: self._send_json(
                200, self.server.auth_service.status()
            ))
            return

        if path == "/favorites":
            params = parse_qs(parsed.query)
            page = params.get("page", ["1"])[0]
            folder_id = params.get("folder_id", ["0"])[0]
            self._guard(lambda: self._send_json(
                200,
                self.server.auth_service.favorites(page, folder_id).to_dict(),
            ))
            return

        if path == "/downloads":
            self._guard(lambda: self._send_json(
                200,
                {
                    "tasks": [
                        task.to_dict()
                        for task in self.server.download_manager.list_tasks()
                    ]
                },
            ))
            return

        if path.startswith("/downloads/"):
            task_id = unquote(path.removeprefix("/downloads/"))
            self._guard(lambda: self._send_json(
                200, self.server.download_manager.get_task(task_id).to_dict()
            ))
            return

        self._send_not_found(path)

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path.rstrip("/") or "/"

        # 始终读完请求体，避免未读取的数据导致连接中断
        # （Windows 会重置仍残留未读字节的 socket）。
        body = self._read_json_body()
        if body is None:
            return

        if path == "/downloads":
            self._guard(lambda: self._send_json(
                201,
                self.server.download_manager.create_download(
                    body.get("album_id", ""),
                    body.get("photo_ids") or [],
                    body.get("output") or "images",
                    # 缺少 "merge" 表示「使用 worker 默认值」；
                    # manager 会把 None 当作「回退到配置的默认值」。
                    body.get("merge"),
                ).to_dict(),
            ))
            return

        if path == "/auth/login":
            self._guard(lambda: self._send_json(
                200,
                self.server.auth_service.login(
                    body.get("username", ""), body.get("password", "")
                ),
            ))
            return

        if path == "/auth/logout":
            self._guard(lambda: self._send_json(
                200, self.server.auth_service.logout()
            ))
            return

        if path.startswith("/downloads/") and path.endswith("/cancel"):
            task_id = unquote(path[len("/downloads/"):-len("/cancel")])
            self._guard(lambda: self._send_json(
                200, self.server.download_manager.cancel_task(task_id).to_dict()
            ))
            return

        if path.startswith("/downloads/") and path.endswith("/retry"):
            task_id = unquote(path[len("/downloads/"):-len("/retry")])
            self._guard(lambda: self._send_json(
                200, self.server.download_manager.retry_task(task_id).to_dict()
            ))
            return

        self._send_not_found(path)

    def do_PUT(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path.rstrip("/") or "/"

        body = self._read_json_body()
        if body is None:
            return

        if path == "/settings":
            self._guard(lambda: self._send_json(
                200, self.server.settings_service.update_settings(body)
            ))
            return

        self._send_not_found(path)

    def do_DELETE(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path.rstrip("/") or "/"

        if path == "/downloads":
            self._guard(lambda: self._send_json(
                200,
                {"removed": self.server.download_manager.clear_history()},
            ))
            return

        if path.startswith("/downloads/"):
            task_id = unquote(path.removeprefix("/downloads/"))
            self._guard(lambda: self._delete_task(task_id))
            return

        self._send_not_found(path)

    def _delete_task(self, task_id: str) -> None:
        self.server.download_manager.delete_task(task_id)
        self._send_json(200, {"task_id": task_id, "deleted": True})

    def _guard(self, action) -> None:
        try:
            action()
        except WorkerError as exc:
            self._send_json(exc.status_code, exc.to_response().to_dict())

    def _read_json_body(self) -> dict | None:
        try:
            length = int(self.headers.get("Content-Length", 0))
        except (TypeError, ValueError):
            length = 0
        raw = self.rfile.read(length) if length > 0 else b""
        if not raw:
            return {}
        try:
            decoded = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            self._send_json(
                400,
                {
                    "code": "invalid_body",
                    "message": "请求体不是合法的 JSON。",
                    "detail": "",
                    "retryable": False,
                },
            )
            return None
        if not isinstance(decoded, dict):
            self._send_json(
                400,
                {
                    "code": "invalid_body",
                    "message": "请求体必须是 JSON 对象。",
                    "detail": "",
                    "retryable": False,
                },
            )
            return None
        return decoded

    def _send_not_found(self, path: str) -> None:
        self._send_json(
            404,
            {
                "code": "not_found",
                "message": "接口不存在。",
                "detail": path,
                "retryable": False,
            },
        )

    def _send_json(self, status_code: int, body: dict) -> None:
        payload = json.dumps(body, ensure_ascii=False).encode("utf-8")
        self.send_response(status_code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)


def create_server(
    host: str,
    port: int,
    service,
    download_manager,
    settings_service=None,
    auth_service=None,
) -> WorkerHttpServer:
    return WorkerHttpServer(
        (host, port),
        WorkerRequestHandler,
        service,
        download_manager,
        settings_service,
        auth_service,
    )