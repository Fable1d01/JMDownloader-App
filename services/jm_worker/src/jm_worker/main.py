from __future__ import annotations

import json
import os
import sys
import threading

from jm_worker.auth_service import AuthService
from jm_worker.downloads import (
    DEFAULT_DOWNLOAD_DIR,
    DEFAULT_IMAGE_FORMAT,
    DEFAULT_IMAGE_THREADS,
    DEFAULT_MAX_CONCURRENT,
    DEFAULT_MERGE,
    DownloadManager,
    coerce_bool,
)
from jm_worker.http_app import create_server
from jm_worker.paths import default_data_dir
from jm_worker.services import WorkerService
from jm_worker.settings_service import (
    KEY_DEFAULT_MERGE,
    KEY_DOWNLOAD_DIR,
    KEY_IMAGE_FORMAT,
    KEY_IMAGE_THREADS,
    KEY_MAX_CONCURRENT,
    SettingsService,
)
from jm_worker.settings_store import SettingsStore
from jm_worker.task_store import TaskStore


HOST = "127.0.0.1"

DEFAULT_DATA_DIR = default_data_dir()


def _watch_parent_via_stdin(server, stream=None) -> None:
    """当父进程消失时关闭服务器。

    启动方 app 会在 worker 的整个生命周期内保持其 stdin 管道打开。当 app 退出时
    （无论是正常退出、崩溃还是被强杀），操作系统都会关闭该管道的写入端，于是这里
    的阻塞读取会返回 EOF（空字节）。这就是我们停止服务并让进程退出的信号，从而避免
    worker 在 app 窗口关闭后残留为孤儿进程。这一机制不依赖 app 发送任何信号，也不
    依赖父进程被杀时级联终止子进程。

    如果 stdin 不可用（例如已分离），读取会立即抛出异常或返回，我们便直接停止监视，
    保留正常的 Ctrl-C / 关闭流程。``stream`` 可注入以便测试，默认使用 stdin 的二进制
    缓冲区。
    """
    if stream is None:
        stdin = sys.stdin
        if stdin is None:
            return
        stream = getattr(stdin, "buffer", stdin)
    try:
        while True:
            chunk = stream.read(1)
            if not chunk:
                break  # EOF：父进程关闭了管道。
    except (OSError, ValueError):
        # stdin 在我们脚下被关闭或不可读；停止监视。
        return
    finally:
        # serve_forever() 运行在主线程上；shutdown() 会解除其阻塞。
        server.shutdown()


def build_startup_message(port: int) -> str:
    return json.dumps(
        {
            "type": "worker-started",
            "host": HOST,
            "port": port,
            "base_url": f"http://{HOST}:{port}",
        },
        ensure_ascii=False,
    )


def main() -> int:
    # jmcomic 会通过 StreamHandler 把每一次 API 调用都打印到 stdout。Flutter 只读取
    # 启动行，之后便不再排空 stdout，于是在 Windows 上约 64KB 的管道缓冲区最终会被填满，
    # 下一次日志写入会让 worker 线程永久阻塞（搜索因此卡死）。从源头关闭该日志。
    from jmcomic import disable_jm_log

    disable_jm_log()

    service = WorkerService()
    download_dir = os.environ.get("JM_DOWNLOAD_DIR", DEFAULT_DOWNLOAD_DIR)
    data_dir = os.environ.get("JM_DATA_DIR", DEFAULT_DATA_DIR)
    os.makedirs(data_dir, exist_ok=True)
    store = TaskStore(os.path.join(data_dir, "tasks.db"))
    settings_store = SettingsStore(os.path.join(data_dir, "settings.db"))
    # 已持久化的 download_dir 会覆盖 env/默认值，因此在设置页选择的目录可以在重启后保留。
    download_dir = settings_store.get(KEY_DOWNLOAD_DIR, download_dir)
    # 恢复已持久化的并发设置，使其在重启后依然生效。
    max_concurrent = settings_store.get(KEY_MAX_CONCURRENT, DEFAULT_MAX_CONCURRENT)
    image_threads = settings_store.get(KEY_IMAGE_THREADS, DEFAULT_IMAGE_THREADS)
    image_format = settings_store.get(KEY_IMAGE_FORMAT, DEFAULT_IMAGE_FORMAT)
    default_merge = coerce_bool(
        settings_store.get(KEY_DEFAULT_MERGE, DEFAULT_MERGE), DEFAULT_MERGE
    )
    download_manager = DownloadManager(
        download_dir=download_dir,
        store=store,
        max_concurrent=max_concurrent,
        image_threads=image_threads,
        image_format=image_format,
        default_merge=default_merge,
    )
    settings_service = SettingsService(settings_store, download_manager)
    # 登录会话（用户名 + cookies）与其他设置共用同一个 store 持久化。
    auth_service = AuthService(store=settings_store)
    server = create_server(
        HOST, 0, service, download_manager, settings_service, auth_service
    )
    _, port = server.server_address
    print(build_startup_message(port), flush=True)
    # 把 worker 的生命周期与启动方 app 绑定：当那个进程退出时，我们的 stdin 管道会
    # 触发 EOF，这个 daemon 线程便会停止服务器，于是 worker 在 app 窗口关闭后绝不会
    # 残留为孤儿进程。
    threading.Thread(
        target=_watch_parent_via_stdin, args=(server,), daemon=True
    ).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        return 0
    finally:
        server.server_close()
        store.close()
        settings_store.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
