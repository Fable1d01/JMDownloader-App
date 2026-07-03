import '../search/models.dart';

/// 登录状态快照，对应 worker 的 `/auth/status`。
class AuthStatus {
  const AuthStatus({required this.loggedIn, required this.username});

  final bool loggedIn;
  final String username;

  static const loggedOut = AuthStatus(loggedIn: false, username: '');

  factory AuthStatus.fromJson(Map<String, Object?> json) {
    return AuthStatus(
      loggedIn: json['logged_in'] as bool? ?? false,
      username: json['username'] as String? ?? '',
    );
  }
}

class FavoriteFolder {
  const FavoriteFolder({required this.folderId, required this.name});

  final String folderId;
  final String name;

  factory FavoriteFolder.fromJson(Map<String, Object?> json) {
    return FavoriteFolder(
      folderId: json['folder_id'] as String? ?? '0',
      name: json['name'] as String? ?? '',
    );
  }
}

/// 收藏列表的一页。条目结构与搜索结果一致，直接复用 [SearchResultItem]，
/// 前端可以沿用搜索结果卡片来渲染。
class FavoritesPage {
  const FavoritesPage({
    required this.page,
    required this.total,
    required this.pageCount,
    required this.folders,
    required this.results,
  });

  final int page;
  final int total;
  final int pageCount;
  final List<FavoriteFolder> folders;
  final List<SearchResultItem> results;

  factory FavoritesPage.fromJson(Map<String, Object?> json) {
    final folders = json['folders'] as List<Object?>? ?? const [];
    final results = json['results'] as List<Object?>? ?? const [];
    return FavoritesPage(
      page: json['page'] as int? ?? 1,
      total: json['total'] as int? ?? 0,
      pageCount: json['page_count'] as int? ?? 1,
      folders: folders
          .cast<Map<String, Object?>>()
          .map(FavoriteFolder.fromJson)
          .toList(growable: false),
      results: results
          .cast<Map<String, Object?>>()
          .map(SearchResultItem.fromJson)
          .toList(growable: false),
    );
  }
}