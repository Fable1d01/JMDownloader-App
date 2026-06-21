import io
import json
import threading
import unittest

from jm_worker.main import _watch_parent_via_stdin, build_startup_message


class _RecordingServer:
    """充当 HTTP 服务器：记录 shutdown() 是否被调用。"""

    def __init__(self):
        self.shutdown_called = threading.Event()

    def shutdown(self):
        self.shutdown_called.set()


class _BlockingStream:
    """一个二进制流，其 read() 会阻塞直到 close()，之后返回 EOF。

    模拟 worker 的 stdin 管道：当父进程存活时它保持打开（read 阻塞），
    一旦父进程关闭管道就返回 b""（EOF）。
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
        # 一个已关闭的流会立即读到 EOF，所以监视器必须
        # 调用 shutdown() 并返回。
        server = _RecordingServer()
        _watch_parent_via_stdin(server, stream=io.BytesIO(b""))
        self.assertTrue(server.shutdown_called.is_set())

    def test_shuts_down_only_after_pipe_closes(self):
        # 只要管道保持打开，监视器就会阻塞；关闭管道（父进程
        # 退出）才会触发 shutdown。
        server = _RecordingServer()
        stream = _BlockingStream()
        thread = threading.Thread(
            target=_watch_parent_via_stdin, args=(server,), kwargs={"stream": stream}
        )
        thread.start()
        try:
            self.assertFalse(server.shutdown_called.wait(timeout=0.2))
            stream.close()  # 父进程“退出”
            self.assertTrue(server.shutdown_called.wait(timeout=2))
        finally:
            stream.close()
            thread.join(timeout=2)

    def test_unreadable_stream_stops_watching_and_shuts_down(self):
        # 抛出异常的流（在我们脚下被关闭）不能让线程崩溃；
        # finally 仍会停止服务器。
        class _BrokenStream:
            def read(self, _n):
                raise ValueError("I/O operation on closed file")

        server = _RecordingServer()
        _watch_parent_via_stdin(server, stream=_BrokenStream())
        self.assertTrue(server.shutdown_called.is_set())


if __name__ == "__main__":
    unittest.main()
