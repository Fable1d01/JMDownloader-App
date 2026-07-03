from dataclasses import asdict, dataclass
from typing import Any


@dataclass(frozen=True)
class EpisodeResponse:
    photo_id: str
    sort_order: int
    title: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class AlbumDetailResponse:
    album_id: str
    title: str
    url: str
    cover_url: str
    authors: list[str]
    tags: list[str]
    description: str
    pub_date: str
    update_date: str
    page_count: int
    episodes: list[EpisodeResponse]

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["episodes"] = [episode.to_dict() for episode in self.episodes]
        return data


@dataclass(frozen=True)
class SearchResultItem:
    album_id: str
    title: str
    cover_url: str
    tags: list[str]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class SearchResponse:
    query: str
    page: int
    total: int
    page_count: int
    results: list[SearchResultItem]

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["results"] = [item.to_dict() for item in self.results]
        return data


@dataclass(frozen=True)
class FavoriteFolderResponse:
    folder_id: str
    name: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class FavoritesResponse:
    page: int
    total: int
    page_count: int
    folders: list[FavoriteFolderResponse]
    results: list[SearchResultItem]

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["folders"] = [folder.to_dict() for folder in self.folders]
        data["results"] = [item.to_dict() for item in self.results]
        return data


@dataclass(frozen=True)
class DownloadTaskResponse:
    task_id: str
    album_id: str
    photo_ids: list[str]
    status: str
    downloaded: int
    total: int
    error: str
    title: str = ""
    output_dir: str = ""
    output_format: str = "images"
    merge: bool = False
    started_at: float | None = None
    finished_at: float | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class ErrorResponse:
    code: str
    message: str
    detail: str
    retryable: bool

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
