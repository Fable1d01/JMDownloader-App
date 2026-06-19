import 'package:flutter/foundation.dart';

import 'models.dart';

abstract class SearchApi {
  Future<SearchResultPage> search(String query, {int page});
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

  Future<void> search(String query, {int page = 1}) async {
    final trimmed = query.trim();
    if (trimmed.isEmpty) {
      status = SearchStatus.failed;
      errorMessage = '请输入搜索关键词';
      notifyListeners();
      return;
    }

    _lastQuery = trimmed;
    status = SearchStatus.loading;
    errorMessage = '';
    notifyListeners();

    try {
      this.page = await _api.search(trimmed, page: page);
      status = SearchStatus.loaded;
    } catch (error) {
      status = SearchStatus.failed;
      errorMessage = error.toString();
    }
    notifyListeners();
  }

  /// Re-runs the last query on a different page; used by pagination controls.
  Future<void> goToPage(int page) async {
    if (_lastQuery.isEmpty) {
      return;
    }
    await search(_lastQuery, page: page);
  }
}
