class SearchResultItem {
  const SearchResultItem({
    required this.albumId,
    required this.title,
    required this.coverUrl,
    required this.tags,
  });

  final String albumId;
  final String title;
  final String coverUrl;
  final List<String> tags;

  factory SearchResultItem.fromJson(Map<String, Object?> json) {
    return SearchResultItem(
      albumId: json['album_id'] as String? ?? '',
      title: json['title'] as String? ?? '',
      coverUrl: json['cover_url'] as String? ?? '',
      tags: (json['tags'] as List<Object?>? ?? const []).cast<String>(),
    );
  }
}

class SearchResultPage {
  const SearchResultPage({
    required this.query,
    required this.page,
    required this.total,
    required this.pageCount,
    required this.results,
  });

  final String query;
  final int page;
  final int total;
  final int pageCount;
  final List<SearchResultItem> results;

  factory SearchResultPage.fromJson(Map<String, Object?> json) {
    final results = json['results'] as List<Object?>? ?? const [];
    return SearchResultPage(
      query: json['query'] as String? ?? '',
      page: json['page'] as int? ?? 1,
      total: json['total'] as int? ?? 0,
      pageCount: json['page_count'] as int? ?? 1,
      results: results
          .cast<Map<String, Object?>>()
          .map(SearchResultItem.fromJson)
          .toList(growable: false),
    );
  }
}
