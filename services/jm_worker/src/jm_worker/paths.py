from __future__ import annotations

import os
import sys

APP_NAME = "JMHelper"


def _home() -> str:
    return os.path.expanduser("~")


def default_data_dir() -> str:
    """Per-user directory for the worker's databases (tasks/settings).

    Defaults to a platform-standard application-data location so packaged
    builds never write next to the executable or into an unpredictable CWD.
    A ``JM_DATA_DIR`` env var still overrides this in :mod:`jm_worker.main`.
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
    """Per-user directory where albums are saved by default.

    Lives under the user's Downloads folder so output is easy to find. The
    settings page (and the ``JM_DOWNLOAD_DIR`` env var) can override it.
    """
    return os.path.join(_home(), "Downloads", APP_NAME)
