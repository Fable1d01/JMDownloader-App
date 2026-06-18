from __future__ import annotations

import re
from collections.abc import Callable

from jm_worker.album_mapper import album_to_response
from jm_worker.errors import WorkerError
from jm_worker.models import AlbumDetailResponse


def _default_client_factory():
    from jmcomic import JmOption

    return JmOption.default().new_jm_client()


def normalize_album_id(raw: str) -> str:
    digits = re.findall(r"\d+", str(raw))
    if not digits:
        raise WorkerError(
            code="invalid_album_id",
            message="请输入有效的 JM ID。",
            detail=f"无法从输入中提取数字：{raw}",
            retryable=False,
            status_code=400,
        )
    return "".join(digits)


class WorkerService:
    def __init__(self, client_factory: Callable[[], object] | None = None) -> None:
        self._client_factory = client_factory or _default_client_factory

    def get_album_detail(self, raw_album_id: str) -> AlbumDetailResponse:
        album_id = normalize_album_id(raw_album_id)
        client = self._client_factory()
        try:
            album = client.get_album_detail(album_id)
        except Exception as exc:
            raise WorkerError(
                code="album_detail_failed",
                message="获取本子详情失败。",
                detail=str(exc),
                retryable=True,
                status_code=502,
            ) from exc
        return album_to_response(album)
