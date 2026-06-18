import unittest

from jm_worker.errors import WorkerError
from jm_worker.services import WorkerService


class FakeClient:
    def __init__(self, album=None, exc=None):
        self.album = album
        self.exc = exc
        self.requested_album_id = None

    def get_album_detail(self, album_id):
        self.requested_album_id = album_id
        if self.exc is not None:
            raise self.exc
        return self.album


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


if __name__ == "__main__":
    unittest.main()
