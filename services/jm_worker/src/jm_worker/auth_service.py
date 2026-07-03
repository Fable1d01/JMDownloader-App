from __future__ import annotations

import json
import threading

from jm_worker.album_mapper import favorite_page_to_response
from jm_worker.errors import WorkerError
from jm_worker.models import FavoritesResponse


# 持久化在 settings store 中的会话键。只保存用户名和登录后的 cookies，
# 绝不保存密码；cookies 失效时收藏接口会失败，由客户端引导重新登录。
KEY_AUTH_USERNAME = "auth_username"
KEY_AUTH_COOKIES = "auth_cookies"


def _default_option_factory():
    from jmcomic import JmOption

    return JmOption.default()


def _default_login_plugin_factory(option):
    from jmcomic import JmLoginPlugin

    return JmLoginPlugin.build(option)


class AuthService:
    """登录禁漫账号并代理收藏夹查询。

    登录通过 jmcomic 内置的 login 插件完成：插件登录后把 cookies 写回
    option，此后从同一 option 构建的 client 都携带登录态（build_jm_client
    有缓存，收藏请求复用登录时的那个 client）。登录成功后把 cookies 与
    用户名持久化，worker 重启时惰性恢复会话。
    """

    def __init__(
        self,
        store=None,
        option_factory=None,
        login_plugin_factory=None,
    ) -> None:
        self._store = store
        self._option_factory = option_factory or _default_option_factory
        self._plugin_factory = login_plugin_factory or _default_login_plugin_factory
        self._lock = threading.Lock()
        self._option = None
        self._username = ""
        # 从 store 恢复出的 cookies；首次用到时才注入新 option（构建 client
        # 会触发网络请求，不能在 worker 启动时就做）。
        self._restored_cookies: dict | None = None
        self._load_persisted()

    def _load_persisted(self) -> None:
        if self._store is None:
            return
        username = self._store.get(KEY_AUTH_USERNAME) or ""
        raw = self._store.get(KEY_AUTH_COOKIES) or ""
        if not username or not raw:
            return
        try:
            cookies = json.loads(raw)
        except json.JSONDecodeError:
            return
        if isinstance(cookies, dict) and cookies:
            self._username = username
            self._restored_cookies = cookies

    def status(self) -> dict:
        with self._lock:
            logged_in = (
                self._option is not None or self._restored_cookies is not None
            )
            return {
                "logged_in": logged_in,
                "username": self._username if logged_in else "",
            }

    def login(self, username, password) -> dict:
        username = str(username or "").strip()
        password = str(password or "")
        if not username or not password:
            raise WorkerError(
                code="invalid_credentials",
                message="用户名和密码不能为空。",
                detail="",
                retryable=False,
                status_code=400,
            )
        option = self._option_factory()
        plugin = self._plugin_factory(option)
        try:
            plugin.invoke(username=username, password=password)
        except Exception as exc:
            raise WorkerError(
                code="login_failed",
                message="登录失败，请检查用户名和密码。",
                detail=str(exc),
                retryable=False,
                status_code=401,
            ) from exc
        with self._lock:
            self._option = option
            self._username = username
            self._restored_cookies = None
        self._persist(username, self._session_cookies(option))
        return self.status()

    def logout(self) -> dict:
        with self._lock:
            self._option = None
            self._username = ""
            self._restored_cookies = None
        if self._store is not None:
            self._store.delete(KEY_AUTH_USERNAME)
            self._store.delete(KEY_AUTH_COOKIES)
        return self.status()

    def favorites(self, page=1, folder_id="0") -> FavoritesResponse:
        try:
            page = int(page)
        except (TypeError, ValueError):
            page = 1
        page = max(1, page)
        folder_id = str(folder_id or "0").strip() or "0"
        client, username = self._require_client()
        try:
            favorite_page = client.favorite_folder(
                page=page, folder_id=folder_id, username=username
            )
        except Exception as exc:
            raise WorkerError(
                code="favorites_failed",
                message="获取收藏列表失败，登录可能已过期。",
                detail=str(exc),
                retryable=True,
                status_code=502,
            ) from exc
        return favorite_page_to_response(favorite_page, page)

    def _require_client(self):
        with self._lock:
            if self._option is None:
                if self._restored_cookies is None:
                    raise WorkerError(
                        code="not_logged_in",
                        message="请先登录。",
                        detail="",
                        retryable=False,
                        status_code=401,
                    )
                # 惰性恢复：把持久化的 cookies 注入新 option，此后构建的
                # client 都带上它们（html 端还需要用户名，见下方传参）。
                option = self._option_factory()
                option.update_cookies(dict(self._restored_cookies))
                self._option = option
            option = self._option
            username = self._username
        try:
            client = option.build_jm_client()
        except Exception as exc:
            raise WorkerError(
                code="favorites_failed",
                message="获取收藏列表失败。",
                detail=str(exc),
                retryable=True,
                status_code=502,
            ) from exc
        return client, username

    @staticmethod
    def _session_cookies(option) -> dict:
        # build_jm_client 有缓存，返回的就是登录插件内部用过的那个 client，
        # 它的 meta_data 里带着登录 cookies。
        try:
            client = option.build_jm_client()
            return dict(client.get_meta_data("cookies") or {})
        except Exception:
            return {}

    def _persist(self, username: str, cookies: dict) -> None:
        if self._store is None or not cookies:
            return
        self._store.set(KEY_AUTH_USERNAME, username)
        self._store.set(KEY_AUTH_COOKIES, json.dumps(cookies, ensure_ascii=False))