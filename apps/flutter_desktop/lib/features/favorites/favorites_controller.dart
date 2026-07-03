import 'package:flutter/foundation.dart';

import 'models.dart';

abstract class AuthApi {
  Future<AuthStatus> getAuthStatus();
  Future<AuthStatus> login(String username, String password);
  Future<AuthStatus> logout();
  Future<FavoritesPage> getFavorites({int page, String folderId});
}

enum FavoritesStatus {
  idle,
  loading,
  loaded,
  failed,
}

/// 管理登录会话与收藏列表。登录态由 worker 持有并持久化，
/// 这里只缓存快照；收藏分页/收藏夹切换都会重新请求 worker。
class FavoritesController extends ChangeNotifier {
  FavoritesController({required AuthApi api}) : _api = api;

  final AuthApi _api;

  AuthStatus auth = AuthStatus.loggedOut;
  bool authLoaded = false;
  bool loggingIn = false;
  String loginError = '';

  FavoritesStatus status = FavoritesStatus.idle;
  FavoritesPage? page;
  String errorMessage = '';
  String _folderId = '0';

  String get folderId => _folderId;

  /// 启动时询问 worker 是否已有持久化的登录会话。
  Future<void> loadAuthStatus() async {
    try {
      auth = await _api.getAuthStatus();
    } catch (_) {
      auth = AuthStatus.loggedOut;
    }
    authLoaded = true;
    notifyListeners();
    if (auth.loggedIn) {
      await loadFavorites();
    }
  }

  /// 登录成功返回 true 并立即拉取收藏第一页；失败时把原因留在
  /// [loginError] 供登录表单展示。
  Future<bool> login(String username, String password) async {
    loggingIn = true;
    loginError = '';
    notifyListeners();
    try {
      auth = await _api.login(username, password);
      loggingIn = false;
      notifyListeners();
      await loadFavorites();
      return true;
    } catch (error) {
      loggingIn = false;
      loginError = error.toString();
      notifyListeners();
      return false;
    }
  }

  Future<void> logout() async {
    try {
      auth = await _api.logout();
    } catch (_) {
      // 即使请求失败也回到未登录视图；worker 侧的会话由它自己维护。
      auth = AuthStatus.loggedOut;
    }
    status = FavoritesStatus.idle;
    page = null;
    _folderId = '0';
    errorMessage = '';
    notifyListeners();
  }

  Future<void> loadFavorites({int page = 1, String? folderId}) async {
    _folderId = folderId ?? _folderId;
    status = FavoritesStatus.loading;
    errorMessage = '';
    notifyListeners();
    try {
      this.page = await _api.getFavorites(page: page, folderId: _folderId);
      status = FavoritesStatus.loaded;
    } catch (error) {
      status = FavoritesStatus.failed;
      errorMessage = error.toString();
    }
    notifyListeners();
  }

  Future<void> goToPage(int page) => loadFavorites(page: page);

  Future<void> selectFolder(String folderId) =>
      loadFavorites(folderId: folderId);
}