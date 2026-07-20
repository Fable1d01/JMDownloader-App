import unittest

from jm_worker import services as services_module
from jm_worker.errors import WorkerError
from jm_worker.services import WorkerService


class FakeClient:
    def __init__(self, album=None, exc=None, search_page=None, search_exc=None):
        self.album = album
        self.exc = exc
        self.search_page = search_page
        self.search_exc = search_exc
        self.requested_album_id = None
        self.searched = None
        self.search_method = None

    def get_album_detail(self, album_id):
        self.requested_album_id = album_id
        if self.exc is not None:
            raise self.exc
        return self.album

    def _record_search(self, method, query, page):
        self.search_method = method
        self.searched = (query, page)
        if self.search_exc is not None:
            raise self.search_exc
        return self.search_page

    def search_site(self, query, page=1):
        return self._record_search("site", query, page)

    def search_work(self, query, page=1):
        return self._record_search("work", query, page)

    def search_author(self, query, page=1):
        return self._record_search("author", query, page)

    def search_tag(self, query, page=1):
        return self._record_search("tag", query, page)


class FakeSearchPage:
    def __init__(self, content, total=0, page_count=1):
        self.content = content
        self.total = total
        self.page_count = page_count


class FakeAlbum:
    album_id = "123"
    name = "测试标题"
    authors = []
    tags = []
    description = ""
    pub_date = ""
    update_date = ""
    page_count = 1
    episode_list = []


class WorkerServiceTest(unittest.TestCase):
    def test_default_constructor_uses_default_client_factory(self):
        service = WorkerService()

        self.assertIs(
            service._client_factory, services_module._default_client_factory
        )

    def test_get_album_detail_uses_client_and_maps_album(self):
        fake_client = FakeClient(album=FakeAlbum())
        service = WorkerService(client_factory=lambda: fake_client)

        response = service.get_album_detail("JM123")

        self.assertEqual(fake_client.requested_album_id, "123")
        self.assertEqual(response.album_id, "123")
        self.assertEqual(response.title, "测试标题")

    def test_get_album_detail_rejects_missing_id(self):
        service = WorkerService(client_factory=lambda: FakeClient(album=FakeAlbum()))

        with self.assertRaises(WorkerError) as raised:
            service.get_album_detail("abc")

        self.assertEqual(raised.exception.code, "invalid_album_id")
        self.assertEqual(raised.exception.status_code, 400)
        self.assertFalse(raised.exception.retryable)

    def test_get_album_detail_translates_request_failure(self):
        service = WorkerService(client_factory=lambda: FakeClient(exc=RuntimeError("network down")))

        with self.assertRaises(WorkerError) as raised:
            service.get_album_detail("123")

        self.assertEqual(raised.exception.code, "album_detail_failed")
        self.assertEqual(raised.exception.status_code, 502)
        self.assertTrue(raised.exception.retryable)
        self.assertIn("network down", raised.exception.detail)


class WorkerSearchTest(unittest.TestCase):
    def test_search_maps_results(self):
        page = FakeSearchPage(
            content=[
                ("123", {"name": "结果一", "tags": ["全彩", "无修正"]}),
                ("456", {"name": "结果二"}),
            ],
            total=42,
            page_count=3,
        )
        fake_client = FakeClient(search_page=page)
        service = WorkerService(client_factory=lambda: fake_client)

        response = service.search("关键词", page=2)

        self.assertEqual(fake_client.searched, ("关键词", 2))
        self.assertEqual(response.query, "关键词")
        self.assertEqual(response.page, 2)
        self.assertEqual(response.total, 42)
        self.assertEqual(response.page_count, 3)
        self.assertEqual(len(response.results), 2)
        first = response.results[0]
        self.assertEqual(first.album_id, "123")
        self.assertEqual(first.title, "结果一")
        self.assertEqual(first.tags, ["全彩", "无修正"])
        self.assertIn("123", first.cover_url)
        # 缺失的 tags 默认返回空列表，而不是抛出异常。
        self.assertEqual(response.results[1].tags, [])

    def test_search_rejects_blank_query(self):
        service = WorkerService(client_factory=lambda: FakeClient())

        with self.assertRaises(WorkerError) as raised:
            service.search("   ", page=1)

        self.assertEqual(raised.exception.code, "invalid_search_query")
        self.assertEqual(raised.exception.status_code, 400)
        self.assertFalse(raised.exception.retryable)

    def test_search_clamps_page_to_minimum(self):
        page = FakeSearchPage(content=[], total=0, page_count=1)
        fake_client = FakeClient(search_page=page)
        service = WorkerService(client_factory=lambda: fake_client)

        service.search("关键词", page=0)

        self.assertEqual(fake_client.searched, ("关键词", 1))

    def test_search_translates_request_failure(self):
        service = WorkerService(
            client_factory=lambda: FakeClient(search_exc=RuntimeError("boom"))
        )

        with self.assertRaises(WorkerError) as raised:
            service.search("关键词", page=1)

        self.assertEqual(raised.exception.code, "search_failed")
        self.assertEqual(raised.exception.status_code, 502)
        self.assertTrue(raised.exception.retryable)
        self.assertIn("boom", raised.exception.detail)

    def test_search_type_routes_to_matching_client_method(self):
        for search_type, expected in [
            ("site", "site"),
            ("work", "work"),
            ("author", "author"),
            ("tag", "tag"),
        ]:
            page = FakeSearchPage(content=[], total=0, page_count=1)
            fake_client = FakeClient(search_page=page)
            service = WorkerService(client_factory=lambda c=fake_client: c)

            service.search("关键词", page=1, search_type=search_type)

            self.assertEqual(fake_client.search_method, expected)

    def test_search_defaults_to_site_type(self):
        page = FakeSearchPage(content=[], total=0, page_count=1)
        fake_client = FakeClient(search_page=page)
        service = WorkerService(client_factory=lambda: fake_client)

        service.search("关键词")

        self.assertEqual(fake_client.search_method, "site")

    def test_search_rejects_unknown_type(self):
        service = WorkerService(client_factory=lambda: FakeClient())

        with self.assertRaises(WorkerError) as raised:
            service.search("关键词", page=1, search_type="actor")

        self.assertEqual(raised.exception.code, "invalid_search_type")
        self.assertEqual(raised.exception.status_code, 400)
        self.assertFalse(raised.exception.retryable)


if __name__ == "__main__":
    unittest.main()
