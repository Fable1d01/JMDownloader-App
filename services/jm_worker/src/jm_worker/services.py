from __future__ import annotations

import re
from collections.abc import Callable

from jm_worker.album_mapper import album_to_response, search_page_to_response
from jm_worker.errors import WorkerError
from jm_worker.models import AlbumDetailResponse, SearchResponse


def _default_client_factory():
    from jmcomic import JmOption

    return JmOption.default().new_jm_client()


# Maps a search type to the jmcomic client method that scopes the query.
# "site" is the default broad search; the others restrict to a single field.
SEARCH_TYPES = ("site", "work", "author", "tag")
DEFAULT_SEARCH_TYPE = "site"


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

    def search(self, query: str, page: int = 1, search_type: str = DEFAULT_SEARCH_TYPE) -> SearchResponse:
        normalized_query = str(query or "").strip()
        if not normalized_query:
            raise WorkerError(
                code="invalid_search_query",
                message="请输入搜索关键词。",
                detail="",
                retryable=False,
                status_code=400,
            )
        search_type = (search_type or DEFAULT_SEARCH_TYPE).strip().lower()
        if search_type not in SEARCH_TYPES:
            raise WorkerError(
                code="invalid_search_type",
                message="不支持的搜索类型。",
                detail=f"{search_type}（支持：{', '.join(SEARCH_TYPES)}）",
                retryable=False,
                status_code=400,
            )
        page = max(1, page)
        client = self._client_factory()
        # "site" searches every field; the others scope to a single one. jmcomic
        # exposes a dedicated convenience method per scope.
        method = {
            "site": "search_site",
            "work": "search_work",
            "author": "search_author",
            "tag": "search_tag",
        }[search_type]
        try:
            search_page = getattr(client, method)(normalized_query, page=page)
        except Exception as exc:
            raise WorkerError(
                code="search_failed",
                message="搜索失败。",
                detail=str(exc),
                retryable=True,
                status_code=502,
            ) from exc
        return search_page_to_response(search_page, normalized_query, page)
