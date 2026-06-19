import os
import tempfile
import unittest

from jm_worker.settings_store import SettingsStore


class SettingsStoreTest(unittest.TestCase):
    def setUp(self):
        fd, self.db_path = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.store = SettingsStore(self.db_path)

    def tearDown(self):
        self.store.close()
        os.remove(self.db_path)

    def test_get_missing_returns_default(self):
        self.assertIsNone(self.store.get("download_dir"))
        self.assertEqual(self.store.get("download_dir", "/fallback"), "/fallback")

    def test_set_and_get(self):
        self.store.set("download_dir", "/tmp/jm-out")
        self.assertEqual(self.store.get("download_dir"), "/tmp/jm-out")

    def test_set_overwrites_existing(self):
        self.store.set("default_output_format", "images")
        self.store.set("default_output_format", "pdf")
        self.assertEqual(self.store.get("default_output_format"), "pdf")

    def test_all_returns_every_pair(self):
        self.store.set("download_dir", "/tmp/jm-out")
        self.store.set("default_output_format", "zip")
        self.assertEqual(
            self.store.all(),
            {"download_dir": "/tmp/jm-out", "default_output_format": "zip"},
        )

    def test_persists_across_reopen(self):
        self.store.set("download_dir", "/tmp/persisted")
        self.store.close()

        reopened = SettingsStore(self.db_path)
        value = reopened.get("download_dir")
        reopened.close()

        self.assertEqual(value, "/tmp/persisted")


if __name__ == "__main__":
    unittest.main()
