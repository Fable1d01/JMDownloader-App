import 'dart:convert';
import 'dart:io';

import '../../features/album_detail/album_detail_controller.dart';
import '../../features/album_detail/models.dart';
import '../../features/download/download_controller.dart';
import '../../features/favorites/favorites_controller.dart';
import '../../features/favorites/models.dart';
import '../../features/search/models.dart';
import '../../features/search/search_controller.dart';
import '../../features/settings/models.dart';
import '../../features/settings/settings_controller.dart';

class WorkerApiClient
    implements AlbumApi, AuthApi, DownloadApi, SearchApi, SettingsApi {
  WorkerApiClient({
    required this.baseUrl,
    HttpClient? httpClient,
  }) : _httpClient = httpClient ?? _localHttpClient();

  /// worker 始终运行在 127.0.0.1 上。在全局/TUN 代理下，默认的
  /// HttpClient 会遵循系统代理，连回环请求也想经代理转发；而代理
  /// 拨不通 worker 的临时端口，调用就会一直挂起直到超时。强制 DIRECT
  /// 可以让 worker 流量完全绕开代理。
  static HttpClient _localHttpClient() {
    return HttpClient()..findProxy = (_) => 'DIRECT';
  }

  final String baseUrl;
  final HttpClient _httpClient;

  Future<bool> health() async {
    final json = await _getJson('/health');
    return json['status'] == 'ok';
  }

  @override
  Future<AlbumDetail> getAlbumDetail(String albumId) async {
    final json = await _getJson('/albums/$albumId');
    return AlbumDetail.fromJson(json);
  }

  @override
  Future<DownloadTask> createDownload(
    String albumId,
    List<String> photoIds, {
    String output = 'images',
    bool? merge,
  }) async {
    final body = <String, Object?>{
      'album_id': albumId,
      'photo_ids': photoIds,
      'output': output,
    };
    // merge 未设置时整个省略，让 worker 回退到它
    // 配置的默认值；只有调用方明确指定了值才发送。
    if (merge != null) {
      body['merge'] = merge;
    }
    final json = await _sendJson('POST', '/downloads', body);
    return DownloadTask.fromJson(json);
  }

  @override
  Future<DownloadTask> getDownload(String taskId) async {
    return DownloadTask.fromJson(await _getJson('/downloads/$taskId'));
  }

  @override
  Future<List<DownloadTask>> listDownloads() async {
    final json = await _getJson('/downloads');
    final tasks = json['tasks'] as List<Object?>? ?? const [];
    return tasks
        .cast<Map<String, Object?>>()
        .map(DownloadTask.fromJson)
        .toList(growable: false);
  }

  @override
  Future<DownloadTask> cancelDownload(String taskId) async {
    return DownloadTask.fromJson(
      await _sendJson('POST', '/downloads/$taskId/cancel', const {}),
    );
  }

  @override
  Future<DownloadTask> retryDownload(String taskId) async {
    return DownloadTask.fromJson(
      await _sendJson('POST', '/downloads/$taskId/retry', const {}),
    );
  }

  @override
  Future<void> deleteDownload(String taskId) async {
    await _sendJson('DELETE', '/downloads/$taskId', const {});
  }

  @override
  Future<List<String>> clearHistory() async {
    final json = await _sendJson('DELETE', '/downloads', const {});
    final removed = json['removed'] as List<Object?>? ?? const [];
    return removed.cast<String>();
  }

  @override
  Future<SearchResultPage> search(
    String query, {
    int page = 1,
    SearchType type = SearchType.site,
  }) async {
    final encoded = Uri.encodeQueryComponent(query);
    final json = await _getJson(
      '/search?query=$encoded&page=$page&type=${type.wire}',
    );
    return SearchResultPage.fromJson(json);
  }

  @override
  Future<AuthStatus> getAuthStatus() async {
    return AuthStatus.fromJson(await _getJson('/auth/status'));
  }

  @override
  Future<AuthStatus> login(String username, String password) async {
    return AuthStatus.fromJson(await _sendJson('POST', '/auth/login', {
      'username': username,
      'password': password,
    }));
  }

  @override
  Future<AuthStatus> logout() async {
    return AuthStatus.fromJson(
      await _sendJson('POST', '/auth/logout', const {}),
    );
  }

  @override
  Future<FavoritesPage> getFavorites({
    int page = 1,
    String folderId = '0',
  }) async {
    final encodedFolder = Uri.encodeQueryComponent(folderId);
    final json =
        await _getJson('/favorites?page=$page&folder_id=$encodedFolder');
    return FavoritesPage.fromJson(json);
  }

  @override
  Future<WorkerSettings> getSettings() async {
    return WorkerSettings.fromJson(await _getJson('/settings'));
  }

  @override
  Future<WorkerSettings> updateSettings({
    String? downloadDir,
    String? defaultOutputFormat,
    int? maxConcurrentDownloads,
    int? imageThreads,
    String? imageFormat,
    bool? defaultMerge,
  }) async {
    final body = <String, Object?>{};
    if (downloadDir != null) {
      body['download_dir'] = downloadDir;
    }
    if (defaultOutputFormat != null) {
      body['default_output_format'] = defaultOutputFormat;
    }
    if (maxConcurrentDownloads != null) {
      body['max_concurrent_downloads'] = maxConcurrentDownloads;
    }
    if (imageThreads != null) {
      body['image_threads'] = imageThreads;
    }
    if (imageFormat != null) {
      body['image_format'] = imageFormat;
    }
    if (defaultMerge != null) {
      body['default_merge'] = defaultMerge;
    }
    return WorkerSettings.fromJson(await _sendJson('PUT', '/settings', body));
  }

  Future<Map<String, Object?>> _getJson(String path) async {
    final request = await _httpClient.getUrl(Uri.parse('$baseUrl$path'));
    return _readJson(await request.close());
  }

  Future<Map<String, Object?>> _sendJson(
    String method,
    String path,
    Map<String, Object?> body,
  ) async {
    final request = await _httpClient.openUrl(method, Uri.parse('$baseUrl$path'));
    final payload = utf8.encode(jsonEncode(body));
    request.headers.contentType = ContentType.json;
    request.headers.contentLength = payload.length;
    request.add(payload);
    return _readJson(await request.close());
  }

  Future<Map<String, Object?>> _readJson(HttpClientResponse response) async {
    final body = await response.transform(utf8.decoder).join();
    final decoded = body.isEmpty
        ? <String, Object?>{}
        : jsonDecode(body) as Map<String, Object?>;
    if (response.statusCode < 200 || response.statusCode >= 300) {
      final message = decoded['message'] as String? ?? 'Worker request failed';
      throw WorkerApiException(response.statusCode, message, decoded);
    }
    return decoded;
  }

  void close() {
    _httpClient.close(force: true);
  }
}

class WorkerApiException implements Exception {
  const WorkerApiException(this.statusCode, this.message, this.body);

  final int statusCode;
  final String message;
  final Map<String, Object?> body;

  @override
  String toString() => 'WorkerApiException($statusCode): $message';
}
