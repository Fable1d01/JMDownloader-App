import 'dart:convert';
import 'dart:io';

import '../../features/album_detail/album_detail_controller.dart';
import '../../features/album_detail/models.dart';
import '../../features/download/download_controller.dart';

class WorkerApiClient implements AlbumApi, DownloadApi {
  WorkerApiClient({
    required this.baseUrl,
    HttpClient? httpClient,
  }) : _httpClient = httpClient ?? HttpClient();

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
  }) async {
    final json = await _sendJson('POST', '/downloads', {
      'album_id': albumId,
      'photo_ids': photoIds,
      'output': output,
    });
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
