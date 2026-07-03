import 'dart:convert';
import 'dart:io';

import 'package:flutter_test/flutter_test.dart';
import 'package:jmdownloader_app/features/album_detail/models.dart';
import 'package:jmdownloader_app/features/favorites/models.dart';
import 'package:jmdownloader_app/features/search/models.dart';
import 'package:jmdownloader_app/features/settings/models.dart';
import 'package:jmdownloader_app/infrastructure/worker/worker_api_client.dart';

Future<HttpServer> startJsonServer(Map<String, Object?> body) async {
  final server = await HttpServer.bind(InternetAddress.loopbackIPv4, 0);
  server.listen((request) {
    final payload = utf8.encode(jsonEncode(body));
    request.response.statusCode = 200;
    request.response.headers.contentType = ContentType.json;
    request.response.add(payload);
    request.response.close();
  });
  return server;
}

/// 一个会记录每个请求的 method/path/body 并返回固定 JSON body 的 server，
/// 让测试可以断言客户端实际发送了什么。
Future<HttpServer> startRecordingServer(
  Map<String, Object?> body,
  List<({String method, String path, String body})> log,
) async {
  final server = await HttpServer.bind(InternetAddress.loopbackIPv4, 0);
  server.listen((request) async {
    final requestBody = await utf8.decoder.bind(request).join();
    log.add((
      method: request.method,
      path: '${request.uri.path}${request.uri.hasQuery ? '?${request.uri.query}' : ''}',
      body: requestBody,
    ));
    final payload = utf8.encode(jsonEncode(body));
    request.response.statusCode = 200;
    request.response.headers.contentType = ContentType.json;
    request.response.add(payload);
    request.response.close();
  });
  return server;
}


void main() {
  test('health returns true when worker status is ok', () async {
    final server = await startJsonServer({'status': 'ok'});
    final client = WorkerApiClient(baseUrl: 'http://127.0.0.1:${server.port}');

    final healthy = await client.health();

    expect(healthy, isTrue);
    await server.close(force: true);
  });

  test('getAlbumDetail decodes album response', () async {
    final server = await startJsonServer({
      'album_id': '123',
      'title': '测试标题',
      'url': 'https://18comic.vip/album/123/',
      'cover_url': 'https://cdn-msp.18comic.vip/media/albums/123_3x4.jpg',
      'authors': ['作者A'],
      'tags': ['标签A'],
      'description': '简介',
      'pub_date': '2024-01-02',
      'update_date': '2024-02-03',
      'page_count': 42,
      'episodes': [
        {'photo_id': '123', 'sort_order': 1, 'title': '第一话'}
      ],
    });
    final client = WorkerApiClient(baseUrl: 'http://127.0.0.1:${server.port}');

    final AlbumDetail album = await client.getAlbumDetail('123');

    expect(album.albumId, '123');
    expect(album.title, '测试标题');
    expect(album.episodes.single.title, '第一话');
    await server.close(force: true);
  });

  test('search encodes the query and decodes the result page', () async {
    final log = <({String method, String path, String body})>[];
    final server = await startRecordingServer({
      'query': '全彩',
      'page': 2,
      'total': 1,
      'page_count': 3,
      'results': [
        {
          'album_id': '123',
          'title': '搜索结果',
          'cover_url': 'https://cdn-msp.18comic.vip/media/albums/123_3x4.jpg',
          'tags': ['全彩'],
        }
      ],
    }, log);
    final client = WorkerApiClient(baseUrl: 'http://127.0.0.1:${server.port}');

    final SearchResultPage page = await client.search('全彩', page: 2);

    expect(log.single.method, 'GET');
    expect(log.single.path, '/search?query=%E5%85%A8%E5%BD%A9&page=2&type=site');
    expect(page.total, 1);
    expect(page.pageCount, 3);
    expect(page.results.single.albumId, '123');
    expect(page.results.single.tags, ['全彩']);
    await server.close(force: true);
  });

  test('getSettings decodes the settings response', () async {
    final server = await startJsonServer({
      'download_dir': '/tmp/jm-out',
      'default_output_format': 'pdf',
    });
    final client = WorkerApiClient(baseUrl: 'http://127.0.0.1:${server.port}');

    final WorkerSettings settings = await client.getSettings();

    expect(settings.downloadDir, '/tmp/jm-out');
    expect(settings.defaultOutputFormat, 'pdf');
    await server.close(force: true);
  });

  test('updateSettings sends only the provided keys via PUT', () async {
    final log = <({String method, String path, String body})>[];
    final server = await startRecordingServer({
      'download_dir': '/new/dir',
      'default_output_format': 'images',
    }, log);
    final client = WorkerApiClient(baseUrl: 'http://127.0.0.1:${server.port}');

    await client.updateSettings(downloadDir: '/new/dir');

    expect(log.single.method, 'PUT');
    expect(log.single.path, '/settings');
    expect(jsonDecode(log.single.body), {'download_dir': '/new/dir'});
    await server.close(force: true);
  });

  test('deleteDownload issues a DELETE on the task path', () async {
    final log = <({String method, String path, String body})>[];
    final server = await startRecordingServer(
      {'task_id': 'task-1', 'deleted': true},
      log,
    );
    final client = WorkerApiClient(baseUrl: 'http://127.0.0.1:${server.port}');

    await client.deleteDownload('task-1');

    expect(log.single.method, 'DELETE');
    expect(log.single.path, '/downloads/task-1');
    await server.close(force: true);
  });

  test('login posts the credentials and decodes the status', () async {
    final log = <({String method, String path, String body})>[];
    final server = await startRecordingServer(
      {'logged_in': true, 'username': 'alice'},
      log,
    );
    final client = WorkerApiClient(baseUrl: 'http://127.0.0.1:${server.port}');

    final AuthStatus status = await client.login('alice', 'secret');

    expect(log.single.method, 'POST');
    expect(log.single.path, '/auth/login');
    expect(jsonDecode(log.single.body),
        {'username': 'alice', 'password': 'secret'});
    expect(status.loggedIn, isTrue);
    expect(status.username, 'alice');
    await server.close(force: true);
  });

  test('getFavorites sends page and folder and decodes the page', () async {
    final log = <({String method, String path, String body})>[];
    final server = await startRecordingServer({
      'page': 2,
      'total': 21,
      'page_count': 2,
      'folders': [
        {'folder_id': '0', 'name': '全部'},
      ],
      'results': [
        {
          'album_id': '123',
          'title': '收藏的本子',
          'cover_url': 'https://cdn-msp.18comic.vip/media/albums/123_3x4.jpg',
          'tags': [],
        }
      ],
    }, log);
    final client = WorkerApiClient(baseUrl: 'http://127.0.0.1:${server.port}');

    final FavoritesPage page = await client.getFavorites(page: 2, folderId: '7');

    expect(log.single.method, 'GET');
    expect(log.single.path, '/favorites?page=2&folder_id=7');
    expect(page.total, 21);
    expect(page.folders.single.name, '全部');
    expect(page.results.single.albumId, '123');
    await server.close(force: true);
  });

  test('clearHistory returns the removed ids', () async {
    final log = <({String method, String path, String body})>[];
    final server = await startRecordingServer(
      {'removed': ['task-1', 'task-2']},
      log,
    );
    final client = WorkerApiClient(baseUrl: 'http://127.0.0.1:${server.port}');

    final removed = await client.clearHistory();

    expect(log.single.method, 'DELETE');
    expect(log.single.path, '/downloads');
    expect(removed, ['task-1', 'task-2']);
    await server.close(force: true);
  });
}
