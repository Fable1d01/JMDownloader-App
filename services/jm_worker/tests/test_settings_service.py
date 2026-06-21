import unittest

from jm_worker.errors import WorkerError
from jm_worker.settings_service import SettingsService


class FakeStore:
    def __init__(self):
        self.values = {}

    def get(self, key, default=None):
        return self.values.get(key, default)

    def set(self, key, value):
        self.values[key] = value


class FakeManager:
    def __init__(self, download_dir="/tmp/jm-out"):
        self._download_dir = download_dir
        self.applied = None
        self._max_concurrent = 3
        self._image_threads = 30
        self._image_format = "png"
        self._default_merge = False
        self.applied_max_concurrent = None
        self.applied_image_threads = None
        self.applied_image_format = None
        self.applied_default_merge = None

    @property
    def download_dir(self):
        return self._download_dir

    def set_download_dir(self, download_dir):
        self._download_dir = download_dir
        self.applied = download_dir

    @property
    def max_concurrent(self):
        return self._max_concurrent

    @property
    def image_threads(self):
        return self._image_threads

    @property
    def image_format(self):
        return self._image_format

    @property
    def default_merge(self):
        return self._default_merge

    def set_max_concurrent(self, value):
        self._max_concurrent = value
        self.applied_max_concurrent = value

    def set_image_threads(self, value):
        self._image_threads = value
        self.applied_image_threads = value

    def set_image_format(self, value):
        self._image_format = value
        self.applied_image_format = value

    def set_default_merge(self, value):
        self._default_merge = value
        self.applied_default_merge = value


class SettingsServiceTest(unittest.TestCase):
    def setUp(self):
        self.store = FakeStore()
        self.manager = FakeManager()
        self.service = SettingsService(self.store, self.manager)

    def test_get_returns_defaults_from_manager(self):
        settings = self.service.get_settings()
        self.assertEqual(settings["download_dir"], "/tmp/jm-out")
        self.assertEqual(settings["default_output_format"], "images")

    def test_get_returns_stored_values(self):
        self.store.set("download_dir", "/custom/dir")
        self.store.set("default_output_format", "pdf")
        settings = self.service.get_settings()
        self.assertEqual(settings["download_dir"], "/custom/dir")
        self.assertEqual(settings["default_output_format"], "pdf")

    def test_update_download_dir_persists_and_applies(self):
        result = self.service.update_settings({"download_dir": "/new/dir"})
        self.assertEqual(self.store.get("download_dir"), "/new/dir")
        self.assertEqual(self.manager.applied, "/new/dir")
        self.assertEqual(result["download_dir"], "/new/dir")

    def test_update_default_output_format_persists(self):
        result = self.service.update_settings({"default_output_format": "zip"})
        self.assertEqual(self.store.get("default_output_format"), "zip")
        self.assertEqual(result["default_output_format"], "zip")

    def test_update_normalizes_output_format_case(self):
        self.service.update_settings({"default_output_format": "PDF"})
        self.assertEqual(self.store.get("default_output_format"), "pdf")

    def test_update_rejects_invalid_output_format(self):
        with self.assertRaises(WorkerError) as ctx:
            self.service.update_settings({"default_output_format": "rar"})
        self.assertEqual(ctx.exception.status_code, 400)
        # 坏值不能被写入。
        self.assertIsNone(self.store.get("default_output_format"))

    def test_update_rejects_blank_download_dir(self):
        with self.assertRaises(WorkerError) as ctx:
            self.service.update_settings({"download_dir": "   "})
        self.assertEqual(ctx.exception.status_code, 400)
        self.assertIsNone(self.manager.applied)

    def test_update_ignores_unknown_keys(self):
        result = self.service.update_settings({"foo": "bar"})
        self.assertNotIn("foo", result)
        self.assertNotIn("foo", self.store.values)

    def test_partial_update_leaves_other_setting_untouched(self):
        self.store.set("default_output_format", "pdf")
        self.service.update_settings({"download_dir": "/only/dir"})
        self.assertEqual(self.store.get("default_output_format"), "pdf")

    def test_get_reports_manager_concurrency_values(self):
        settings = self.service.get_settings()
        self.assertEqual(settings["max_concurrent_downloads"], 3)
        self.assertEqual(settings["image_threads"], 30)

    def test_update_max_concurrent_persists_and_applies(self):
        result = self.service.update_settings({"max_concurrent_downloads": 5})
        self.assertEqual(self.store.get("max_concurrent_downloads"), "5")
        self.assertEqual(self.manager.applied_max_concurrent, 5)
        self.assertEqual(result["max_concurrent_downloads"], 5)

    def test_update_image_threads_persists_and_applies(self):
        result = self.service.update_settings({"image_threads": 12})
        self.assertEqual(self.store.get("image_threads"), "12")
        self.assertEqual(self.manager.applied_image_threads, 12)
        self.assertEqual(result["image_threads"], 12)

    def test_update_clamps_out_of_range_concurrency(self):
        # 超过上限会被钳制下来；存储和应用的值都是有界的。
        self.service.update_settings(
            {"max_concurrent_downloads": 999, "image_threads": 999}
        )
        self.assertEqual(self.store.get("max_concurrent_downloads"), "10")
        self.assertEqual(self.store.get("image_threads"), "50")

    def test_get_defaults_image_format_to_png(self):
        self.assertEqual(self.service.get_settings()["image_format"], "png")

    def test_update_image_format_persists_and_applies(self):
        result = self.service.update_settings({"image_format": "jpg"})
        self.assertEqual(self.store.get("image_format"), "jpg")
        self.assertEqual(self.manager.applied_image_format, "jpg")
        self.assertEqual(result["image_format"], "jpg")

    def test_update_normalizes_unknown_image_format_to_png(self):
        # 不支持的值会回退到默认值而不是抛出异常，
        # 与 normalize_image_format 的宽松行为保持一致。
        result = self.service.update_settings({"image_format": "tiff"})
        self.assertEqual(self.store.get("image_format"), "png")
        self.assertEqual(result["image_format"], "png")

    def test_get_defaults_merge_to_false(self):
        self.assertEqual(self.service.get_settings()["default_merge"], False)

    def test_update_default_merge_persists_and_applies(self):
        result = self.service.update_settings({"default_merge": True})
        # 存储只保留字符串；开关以 "1"/"0" 持久化。
        self.assertEqual(self.store.get("default_merge"), "1")
        self.assertEqual(self.manager.applied_default_merge, True)
        self.assertEqual(result["default_merge"], True)

    def test_update_default_merge_coerces_string(self):
        result = self.service.update_settings({"default_merge": "true"})
        self.assertEqual(self.store.get("default_merge"), "1")
        self.assertEqual(result["default_merge"], True)


if __name__ == "__main__":
    unittest.main()
