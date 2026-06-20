import io
import json
import threading
import unittest

from jm_worker.main import _watch_parent_via_stdin, build_startup_message


class _RecordingServer:
    """Stands in for the HTTP server: records that shutdown() was called."""

    def __init__(self):
        self.shutdown_called = threading.Event()

    def shutdown(self):
        self.shutdown_called.set()


class _BlockingStream:
    """A binary stream whose read() blocks until close(), then returns EOF.

    Mimics the worker's stdin pipe: it stays open (read blocks) while the
    parent lives, and returns b"" (EOF) once the parent closes the pipe.
    """

    def __init__(self):
        self._closed = threading.Event()

    def read(self, _n):
        self._closed.wait()
        return b""  # EOF

    def close(self):
        self._closed.set()


class MainTest(unittest.TestCase):
    def test_build_startup_message(self):
        message = build_startup_message(52123)

        data = json.loads(message)
        self.assertEqual(data["type"], "worker-started")
        self.assertEqual(data["host"], "127.0.0.1")
        self.assertEqual(data["port"], 52123)
        self.assertEqual(data["base_url"], "http://127.0.0.1:52123")


class WatchParentTest(unittest.TestCase):
    def test_shuts_down_on_eof(self):
        # An already-closed stream reads EOF immediately, so the watcher must
        # call shutdown() and return.
        server = _RecordingServer()
        _watch_parent_via_stdin(server, stream=io.BytesIO(b""))
        self.assertTrue(server.shutdown_called.is_set())

    def test_shuts_down_only_after_pipe_closes(self):
        # While the pipe stays open the watcher blocks; closing it (the parent
        # exiting) is what triggers shutdown.
        server = _RecordingServer()
        stream = _BlockingStream()
        thread = threading.Thread(
            target=_watch_parent_via_stdin, args=(server,), kwargs={"stream": stream}
        )
        thread.start()
        try:
            self.assertFalse(server.shutdown_called.wait(timeout=0.2))
            stream.close()  # parent "exits"
            self.assertTrue(server.shutdown_called.wait(timeout=2))
        finally:
            stream.close()
            thread.join(timeout=2)

    def test_unreadable_stream_stops_watching_and_shuts_down(self):
        # A stream that raises (closed underneath us) must not crash the thread;
        # the finally still stops the server.
        class _BrokenStream:
            def read(self, _n):
                raise ValueError("I/O operation on closed file")

        server = _RecordingServer()
        _watch_parent_via_stdin(server, stream=_BrokenStream())
        self.assertTrue(server.shutdown_called.is_set())


if __name__ == "__main__":
    unittest.main()
