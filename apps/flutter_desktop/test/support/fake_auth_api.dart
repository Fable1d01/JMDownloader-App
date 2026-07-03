import 'package:jmdownloader_app/features/favorites/favorites_controller.dart';
import 'package:jmdownloader_app/features/favorites/models.dart';
import 'package:jmdownloader_app/features/search/models.dart';

/// 用于 widget 测试的极简 [AuthApi]：内存中维护登录态，
/// 返回一页固定的收藏内容，并记录调用参数。
class FakeAuthApi implements AuthApi {
  AuthStatus current = AuthStatus.loggedOut;
  Object? loginError;
  final List<({String username, String password})> logins = [];
  final List<({int page, String folderId})> favoriteRequests = [];

  FavoritesPage Function(int page, String folderId)? responder;

  FavoritesPage _defaultPage(int page, String folderId) {
    return FavoritesPage(
      page: page,
      total: 1,
      pageCount: 1,
      folders: const [FavoriteFolder(folderId: '0', name: '全部')],
      results: const [
        SearchResultItem(
          albumId: '123',
          title: '收藏的本子',
          coverUrl: 'https://cdn-msp.18comic.vip/media/albums/123_3x4.jpg',
          tags: [],
        ),
      ],
    );
  }

  @override
  Future<AuthStatus> getAuthStatus() async => current;

  @override
  Future<AuthStatus> login(String username, String password) async {
    logins.add((username: username, password: password));
    if (loginError != null) {
      throw loginError!;
    }
    current = AuthStatus(loggedIn: true, username: username);
    return current;
  }

  @override
  Future<AuthStatus> logout() async {
    current = AuthStatus.loggedOut;
    return current;
  }

  @override
  Future<FavoritesPage> getFavorites({
    int page = 1,
    String folderId = '0',
  }) async {
    favoriteRequests.add((page: page, folderId: folderId));
    return (responder ?? _defaultPage)(page, folderId);
  }
}