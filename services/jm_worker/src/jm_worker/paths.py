from __future__ import annotations

import os
import sys

APP_NAME = "JMHelper"


def _home() -> str:
    return os.path.expanduser("~")


def default_data_dir() -> str:
    """worker 数据库（任务/设置）所在的每用户目录。

    默认指向平台标准的应用数据位置，这样打包后的构建绝不会写到可执行文件旁边，
    也不会写进不可预测的 CWD。``JM_DATA_DIR`` 环境变量仍可在 :mod:`jm_worker.main`
    中覆盖该位置。
    """
    if sys.platform == "win32":
        base = os.environ.get("LOCALAPPDATA") or os.path.join(
            _home(), "AppData", "Local"
        )
        return os.path.join(base, APP_NAME, "data")
    if sys.platform == "darwin":
        return os.path.join(_home(), "Library", "Application Support", APP_NAME)
    base = os.environ.get("XDG_DATA_HOME") or os.path.join(_home(), ".local", "share")
    return os.path.join(base, APP_NAME)


def default_download_dir() -> str:
    """默认保存本子的按用户目录。

    位于用户的 Downloads 文件夹下，便于查找输出文件。设置页（以及
    ``JM_DOWNLOAD_DIR`` 环境变量）可以覆盖该目录。
    """
    return os.path.join(_home(), "Downloads", APP_NAME)
