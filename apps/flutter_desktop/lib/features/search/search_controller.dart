import 'package:flutter/foundation.dart';

import 'models.dart';

/// Scope a search to a single field. Mirrors the worker's `type` query param
/// and jmcomic's typed search methods.
enum SearchType {
  site('site', '综合'),
  work('work', '作品名'),
  author('author', '作者'),
  tag('tag', '标签');

  const SearchType(this.wire, this.label);

  /// Value sent to the worker's `/search?type=` parameter.
  final String wire;

  /// Human-facing label shown in the filter control.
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

  /// Re-runs the last query (and type) on a different page; used by pagination.
  Future<void> goToPage(int page) async {
    if (_lastQuery.isEmpty) {
      return;
    }
    await search(_lastQuery, page: page, type: _lastType);
  }
}
