from __future__ import annotations

from jm_worker.models import (
    AlbumDetailResponse,
    EpisodeResponse,
    FavoriteFolderResponse,
    FavoritesResponse,
    SearchResponse,
    SearchResultItem,
)


def _string_list(value) -> list[str]:
    if value is None:
        return []
    return [str(item) for item in value]


def _string_value(value, default: str = "") -> str:
    if value is None:
        return default
    return str(value)


def _int_value(value, default: int = 0) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _album_url(album_id: str) -> str:
    return f"https://18comic.vip/album/{album_id}/"


def _cover_url(album_id: str) -> str:
    return f"https://cdn-msp.18comic.vip/media/albums/{album_id}_3x4.jpg"


def album_to_response(album) -> AlbumDetailResponse:
    album_id = _string_value(getattr(album, "album_id", ""))

    episodes = [
        EpisodeResponse(
            photo_id=_string_value(photo_id),
            sort_order=_int_value(sort_order),
            title=_string_value(title).strip(),
        )
        for photo_id, sort_order, title in getattr(album, "episode_list", [])
    ]

    return AlbumDetailResponse(
        album_id=album_id,
        title=_string_value(getattr(album, "name", "")),
        url=_album_url(album_id),
        cover_url=_cover_url(album_id),
        authors=_string_list(getattr(album, "authors", [])),
        tags=_string_list(getattr(album, "tags", [])),
        description=_string_value(getattr(album, "description", "")),
        pub_date=_string_value(getattr(album, "pub_date", "")),
        update_date=_string_value(getattr(album, "update_date", "")),
        page_count=_int_value(getattr(album, "page_count", 0)),
        episodes=episodes,
    )


def search_page_to_response(page, query: str, page_number: int) -> SearchResponse:
    # JM id 查询会重定向到单个本子，jmcomic 会把它包装成只含一项的
    # 分页结果。这里统一按普通结果列表处理。
    results = [
        SearchResultItem(
            album_id=_string_value(album_id),
            title=_string_value(ainfo.get("name", "")).strip(),
            cover_url=_cover_url(_string_value(album_id)),
            tags=_string_list(ainfo.get("tags", [])),
        )
        for album_id, ainfo in getattr(page, "content", [])
    ]
    return SearchResponse(
        query=query,
        page=page_number,
        total=_int_value(getattr(page, "total", len(results))),
        page_count=_int_value(getattr(page, "page_count", 1)),
        results=results,
    )


def favorite_page_to_response(page, page_number: int) -> FavoritesResponse:
    # JmFavoritePage 的 content 与搜索页同构（album_id + {name, ...}），
    # 复用 SearchResultItem，前端可以直接沿用搜索结果卡片。
    results = [
        SearchResultItem(
            album_id=_string_value(album_id),
            title=_string_value(ainfo.get("name", "")).strip(),
            cover_url=_cover_url(_string_value(album_id)),
            tags=_string_list(ainfo.get("tags", [])),
        )
        for album_id, ainfo in getattr(page, "content", [])
    ]
    folders = [
        FavoriteFolderResponse(
            folder_id=_string_value(folder_id),
            name=_string_value(name).strip(),
        )
        for folder_id, name in getattr(page, "iter_folder_id_name", lambda: [])()
    ]
    return FavoritesResponse(
        page=page_number,
        total=_int_value(getattr(page, "total", len(results))),
        page_count=_int_value(getattr(page, "page_count", 1)),
        folders=folders,
        results=results,
    )
