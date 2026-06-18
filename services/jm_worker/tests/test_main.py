import json
import unittest

from jm_worker.main import build_startup_message


class MainTest(unittest.TestCase):
    def test_build_startup_message(self):
        message = build_startup_message(52123)

        data = json.loads(message)
        self.assertEqual(data["type"], "worker-started")
        self.assertEqual(data["host"], "127.0.0.1")
        self.assertEqual(data["port"], 52123)
        self.assertEqual(data["base_url"], "http://127.0.0.1:52123")


if __name__ == "__main__":
    unittest.main()
