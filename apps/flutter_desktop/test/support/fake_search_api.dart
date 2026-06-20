import 'package:flutter_desktop/features/search/models.dart';
import 'package:flutter_desktop/features/search/search_controller.dart';

/// Minimal [SearchApi] for widget tests: returns a fixed result page and
/// records the queries it was asked for.
class FakeSearchApi implements SearchApi {
  final List<({String query, int page, SearchType type})> queries = [];
  SearchResultPage Function(String query, int page)? responder;

  @override
  Future<SearchResultPage> search(
    String query, {
    int page = 1,
    SearchType type = SearchType.site,
  }) async {
    queries.add((query: query, page: page, type: type));
    final build = responder;
    if (build != null) {
      return build(query, page);
    }
    return SearchResultPage(
      query: query,
      page: page,
      total: 1,
      pageCount: 1,
      results: const [
        SearchResultItem(
          albumId: '123',
          title: '搜索结果',
          coverUrl: 'https://cdn-msp.18comic.vip/media/albums/123_3x4.jpg',
          tags: ['全彩'],
        ),
      ],
    );
  }
}
