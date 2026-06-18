from __future__ import annotations

from jm_worker.models import AlbumDetailResponse, EpisodeResponse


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
