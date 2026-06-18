import unittest

from jm_worker.album_mapper import album_to_response


class FakeAlbum:
    album_id = "123"
    name = "测试标题"
    authors = ["作者A", "作者B"]
    tags = ["标签A"]
    description = "简介文本"
    pub_date = "2024-01-02"
    update_date = "2024-02-03"
    page_count = "42"
    episode_list = [
        ("123", "1", "第一话"),
        ("124", "2", "第二话"),
    ]


class AlbumMapperTest(unittest.TestCase):
    def test_album_to_response_normalizes_album_detail(self):
        response = album_to_response(FakeAlbum())

        self.assertEqual(response.album_id, "123")
        self.assertEqual(response.title, "测试标题")
        self.assertEqual(response.url, "https://18comic.vip/album/123/")
        self.assertEqual(response.cover_url, "https://cdn-msp.18comic.vip/media/albums/123_3x4.jpg")
        self.assertEqual(response.authors, ["作者A", "作者B"])
        self.assertEqual(response.tags, ["标签A"])
        self.assertEqual(response.description, "简介文本")
        self.assertEqual(response.pub_date, "2024-01-02")
        self.assertEqual(response.update_date, "2024-02-03")
        self.assertEqual(response.page_count, 42)
        self.assertEqual(response.episodes[0].photo_id, "123")
        self.assertEqual(response.episodes[0].sort_order, 1)
        self.assertEqual(response.episodes[0].title, "第一话")

    def test_album_to_response_defaults_missing_lists(self):
        class MinimalAlbum:
            album_id = "456"
            name = "最小标题"
            episode_list = []

        response = album_to_response(MinimalAlbum())

        self.assertEqual(response.authors, [])
        self.assertEqual(response.tags, [])
        self.assertEqual(response.description, "")
        self.assertEqual(response.page_count, 0)
        self.assertEqual(response.episodes, [])


if __name__ == "__main__":
    unittest.main()
