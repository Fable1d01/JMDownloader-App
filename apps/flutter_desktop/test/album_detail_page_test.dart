import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:jmdownloader_app/features/album_detail/album_detail_controller.dart';
import 'package:jmdownloader_app/features/album_detail/album_detail_page.dart';
import 'package:jmdownloader_app/features/album_detail/models.dart';
import 'package:jmdownloader_app/features/download/download_controller.dart';

import 'support/fake_download_api.dart';

class FakeAlbumApi implements AlbumApi {
  @override
  Future<AlbumDetail> getAlbumDetail(String albumId) async {
    return const AlbumDetail(
      albumId: '123',
      title: '测试标题',
      url: 'https://18comic.vip/album/123/',
      coverUrl: 'https://cdn-msp.18comic.vip/media/albums/123_3x4.jpg',
      authors: ['作者A'],
      tags: ['标签A'],
      description: '简介',
      pubDate: '2024-01-02',
      updateDate: '2024-02-03',
      pageCount: 42,
      episodes: [
        AlbumEpisode(photoId: '123', sortOrder: 1, title: '第一话'),
      ],
    );
  }
}

void main() {
  testWidgets('renders album detail and downloads', (tester) async {
    final controller = AlbumDetailController(api: FakeAlbumApi());
    final downloadApi = FakeDownloadApi();
    final downloadController = DownloadController(api: downloadApi);
    // 页面是在 fetch 已经进行时才推入的，所以先预热
    // controller，而不是在页面里输入 id。
    await controller.fetch('123');

    await tester.pumpWidget(
      MaterialApp(
        home: AlbumDetailPage(
          controller: controller,
          downloadController: downloadController,
        ),
      ),
    );
    await tester.pumpAndSettle();

    // 标题同时显示在 AppBar 和正文标题中。
    expect(find.text('测试标题'), findsNWidgets(2));
    expect(find.text('JM123'), findsOneWidget);
    expect(find.text('第一话'), findsOneWidget);

    await tester.tap(find.text('下载全部'));
    await tester.pump();
    expect(downloadApi.created.single.albumId, '123');
    expect(downloadApi.created.single.photoIds, isEmpty);
  });
}
