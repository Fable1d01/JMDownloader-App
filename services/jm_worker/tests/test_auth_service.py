import json
import unittest

from jm_worker.auth_service import (
    KEY_AUTH_COOKIES,
    KEY_AUTH_USERNAME,
    AuthService,
)
from jm_worker.errors import WorkerError


class FakeStore:
    def __init__(self):
        self.values = {}

    def get(self, key, default=None):
        return self.values.get(key, default)

    def set(self, key, value):
        self.values[key] = value

    def delete(self, key):
        self.values.pop(key, None)


class FakeFavoritePage:
    def __init__(self, content=None, folders=None, total=0, page_count=1):
        self.content = content or []
        self._folders = folders or []
        self.total = total
        self.page_count = page_count

    def iter_folder_id_name(self):
        yield from self._folders


class FakeClient:
    def __init__(self, favorite_page=None, favorite_exc=None):
        self.favorite_page = favorite_page or FakeFavoritePage()
        self.favorite_exc = favorite_exc
        self.favorite_calls = []
        self.meta = {"cookies": {"AVS": "token"}}

    def favorite_folder(self, page=1, folder_id="0", username="", **kwargs):
        self.favorite_calls.append((page, folder_id, username))
        if self.favorite_exc is not None:
            raise self.favorite_exc
        return self.favorite_page

    def get_meta_data(self, key=None, dv=None):
        if key is None:
            return self.meta
        return self.meta.get(key, dv)


class FakeOption:
    def __init__(self, client):
        self.client = client
        self.cookies_updates = []

    def build_jm_client(self, **kwargs):
        return self.client

    def update_cookies(self, cookies):
        self.cookies_updates.append(cookies)


class FakePlugin:
    def __init__(self, option, exc=None):
        self.option = option
        self.exc = exc
        self.invoked = None

    def invoke(self, username, password):
        self.invoked = (username, password)
        if self.exc is not None:
            raise self.exc


def make_service(store=None, client=None, login_exc=None):
    client = client or FakeClient()
    option = FakeOption(client)
    plugins = []

    def plugin_factory(opt):
        plugin = FakePlugin(opt, exc=login_exc)
        plugins.append(plugin)
        return plugin

    service = AuthService(
        store=store,
        option_factory=lambda: option,
        login_plugin_factory=plugin_factory,
    )
    return service, option, client, plugins


class AuthServiceLoginTest(unittest.TestCase):
    def test_initial_status_is_logged_out(self):
        service, *_ = make_service()

        self.assertEqual(service.status(), {"logged_in": False, "username": ""})

    def test_login_invokes_plugin_and_updates_status(self):
        service, _, _, plugins = make_service()

        result = service.login("alice", "secret")

        self.assertEqual(plugins[0].invoked, ("alice", "secret"))
        self.assertEqual(result, {"logged_in": True, "username": "alice"})

    def test_login_rejects_blank_credentials(self):
        service, *_ = make_service()

        for username, password in [("", "pw"), ("user", ""), ("  ", "pw")]:
            with self.assertRaises(WorkerError) as raised:
                service.login(username, password)
            self.assertEqual(raised.exception.code, "invalid_credentials")
            self.assertEqual(raised.exception.status_code, 400)

    def test_login_failure_translates_to_worker_error(self):
        service, *_ = make_service(login_exc=RuntimeError("bad password"))

        with self.assertRaises(WorkerError) as raised:
            service.login("alice", "wrong")

        self.assertEqual(raised.exception.code, "login_failed")
        self.assertEqual(raised.exception.status_code, 401)
        self.assertIn("bad password", raised.exception.detail)
        self.assertEqual(service.status()["logged_in"], False)

    def test_login_persists_session(self):
        store = FakeStore()
        service, *_ = make_service(store=store)

        service.login("alice", "secret")

        self.assertEqual(store.values[KEY_AUTH_USERNAME], "alice")
        self.assertEqual(
            json.loads(store.values[KEY_AUTH_COOKIES]), {"AVS": "token"}
        )

    def test_logout_clears_session_and_store(self):
        store = FakeStore()
        service, *_ = make_service(store=store)
        service.login("alice", "secret")

        result = service.logout()

        self.assertEqual(result, {"logged_in": False, "username": ""})
        self.assertNotIn(KEY_AUTH_USERNAME, store.values)
        self.assertNotIn(KEY_AUTH_COOKIES, store.values)


class AuthServiceFavoritesTest(unittest.TestCase):
    def test_favorites_requires_login(self):
        service, *_ = make_service()

        with self.assertRaises(WorkerError) as raised:
            service.favorites()

        self.assertEqual(raised.exception.code, "not_logged_in")
        self.assertEqual(raised.exception.status_code, 401)

    def test_favorites_maps_page(self):
        page = FakeFavoritePage(
            content=[
                ("123", {"name": "收藏一", "tags": ["全彩"]}),
                ("456", {"name": "收藏二"}),
            ],
            folders=[("0", "全部"), ("7", "精选")],
            total=42,
            page_count=3,
        )
        service, _, client, _ = make_service(client=FakeClient(favorite_page=page))
        service.login("alice", "secret")

        response = service.favorites(page=2, folder_id="7")

        self.assertEqual(client.favorite_calls, [(2, "7", "alice")])
        self.assertEqual(response.page, 2)
        self.assertEqual(response.total, 42)
        self.assertEqual(response.page_count, 3)
        self.assertEqual(len(response.results), 2)
        self.assertEqual(response.results[0].album_id, "123")
        self.assertEqual(response.results[0].title, "收藏一")
        self.assertEqual(response.results[0].tags, ["全彩"])
        self.assertEqual(response.results[1].tags, [])
        self.assertEqual(
            [(f.folder_id, f.name) for f in response.folders],
            [("0", "全部"), ("7", "精选")],
        )

    def test_favorites_clamps_page_and_folder(self):
        service, _, client, _ = make_service()
        service.login("alice", "secret")

        service.favorites(page="abc", folder_id="")

        self.assertEqual(client.favorite_calls, [(1, "0", "alice")])

    def test_favorites_failure_translates_to_worker_error(self):
        service, *_ = make_service(
            client=FakeClient(favorite_exc=RuntimeError("expired"))
        )
        service.login("alice", "secret")

        with self.assertRaises(WorkerError) as raised:
            service.favorites()

        self.assertEqual(raised.exception.code, "favorites_failed")
        self.assertEqual(raised.exception.status_code, 502)
        self.assertTrue(raised.exception.retryable)
        self.assertIn("expired", raised.exception.detail)

    def test_restores_session_from_store(self):
        store = FakeStore()
        store.set(KEY_AUTH_USERNAME, "alice")
        store.set(KEY_AUTH_COOKIES, json.dumps({"AVS": "token"}))
        service, option, client, _ = make_service(store=store)

        self.assertEqual(
            service.status(), {"logged_in": True, "username": "alice"}
        )

        service.favorites()

        # 恢复路径要把持久化的 cookies 注入 option 再构建 client。
        self.assertEqual(option.cookies_updates, [{"AVS": "token"}])
        self.assertEqual(client.favorite_calls, [(1, "0", "alice")])

    def test_corrupt_persisted_cookies_are_ignored(self):
        store = FakeStore()
        store.set(KEY_AUTH_USERNAME, "alice")
        store.set(KEY_AUTH_COOKIES, "{not-json")
        service, *_ = make_service(store=store)

        self.assertEqual(service.status()["logged_in"], False)


if __name__ == "__main__":
    unittest.main()