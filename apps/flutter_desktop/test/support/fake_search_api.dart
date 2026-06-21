import 'package:jmdownloader_app/features/search/models.dart';
import 'package:jmdownloader_app/features/search/search_controller.dart';

/// 用于 widget 测试的极简 [SearchApi]：返回固定的结果页，
/// 并记录被请求的查询。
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
