import 'dart:convert';
import 'dart:io';

import 'package:flutter_test/flutter_test.dart';
import 'package:flutter_desktop/features/album_detail/models.dart';
import 'package:flutter_desktop/infrastructure/worker/worker_api_client.dart';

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
}
