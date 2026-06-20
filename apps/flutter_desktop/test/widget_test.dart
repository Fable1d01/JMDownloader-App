import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:flutter_desktop/app/app_shell.dart';
import 'package:flutter_desktop/features/album_detail/album_detail_controller.dart';
import 'package:flutter_desktop/features/album_detail/models.dart';
import 'package:flutter_desktop/features/download/download_controller.dart';
import 'package:flutter_desktop/features/search/search_controller.dart';
import 'package:flutter_desktop/features/settings/settings_controller.dart';

import 'support/fake_download_api.dart';
import 'support/fake_search_api.dart';
import 'support/fake_settings_api.dart';

class SmokeAlbumApi implements AlbumApi {
  @override
  Future<AlbumDetail> getAlbumDetail(String albumId) async {
    return const AlbumDetail(
      albumId: '123',
      title: '测试标题',
      url: 'https://18comic.vip/album/123/',
      coverUrl: 'https://cdn-msp.18comic.vip/media/albums/123_3x4.jpg',
      authors: [],
      tags: [],
      description: '',
      pubDate: '',
      updateDate: '',
      pageCount: 1,
      episodes: [],
    );
  }
}

void main() {
  testWidgets('renders JM Helper app shell', (WidgetTester tester) async {
    await tester.pumpWidget(
      MaterialApp(
        home: AppShell(
          albumDetailController: AlbumDetailController(api: SmokeAlbumApi()),
          downloadController: DownloadController(api: FakeDownloadApi()),
          searchController: SearchResultsController(api: FakeSearchApi()),
          settingsController: SettingsController(api: FakeSettingsApi()),
        ),
      ),
    );

    expect(find.text('Search'), findsOneWidget);
    expect(find.text('Queue'), findsOneWidget);
    expect(find.text('History'), findsOneWidget);
    expect(find.text('Settings'), findsOneWidget);
    // Search is the entry page; its filter chips and search button are present.
    expect(find.text('搜索'), findsOneWidget);
    expect(find.text('综合'), findsOneWidget);
  });
}
