import 'package:flutter/foundation.dart';

import 'models.dart';

/// 将搜索限定到单个字段。对应 worker 的 `type` 查询参数，
/// 以及 jmcomic 的分类型搜索方法。
enum SearchType {
  site('site', '综合'),
  work('work', '作品名'),
  author('author', '作者'),
  tag('tag', '标签');

  const SearchType(this.wire, this.label);

  /// 发送给 worker `/search?type=` 参数的值。
  final String wire;

  /// 在筛选控件中展示的、面向用户的标签文案。
  final String label;
}

abstract class SearchApi {
  Future<SearchResultPage> search(
    String query, {
    int page,
    SearchType type,
  });
}

enum SearchStatus {
  idle,
  loading,
  loaded,
  failed,
}

class SearchResultsController extends ChangeNotifier {
  SearchResultsController({required SearchApi api}) : _api = api;

  final SearchApi _api;

  SearchStatus status = SearchStatus.idle;
  SearchResultPage? page;
  String errorMessage = '';
  String _lastQuery = '';
  SearchType _lastType = SearchType.site;

  Future<void> search(
    String query, {
    int page = 1,
    SearchType type = SearchType.site,
  }) async {
    final trimmed = query.trim();
    if (trimmed.isEmpty) {
      status = SearchStatus.failed;
      errorMessage = '请输入搜索关键词';
      notifyListeners();
      return;
    }

    _lastQuery = trimmed;
    _lastType = type;
    status = SearchStatus.loading;
    errorMessage = '';
    notifyListeners();

    try {
      this.page = await _api.search(trimmed, page: page, type: type);
      status = SearchStatus.loaded;
    } catch (error) {
      status = SearchStatus.failed;
      errorMessage = error.toString();
    }
    notifyListeners();
  }

  /// 在另一页上重新执行上一次的查询（及类型）；供分页使用。
  Future<void> goToPage(int page) async {
    if (_lastQuery.isEmpty) {
      return;
    }
    await search(_lastQuery, page: page, type: _lastType);
  }
}
