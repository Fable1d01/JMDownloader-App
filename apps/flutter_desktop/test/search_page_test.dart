import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:flutter_desktop/features/search/models.dart';
import 'package:flutter_desktop/features/search/search_controller.dart';
import 'package:flutter_desktop/features/search/search_page.dart';

import 'support/fake_search_api.dart';

void main() {
  testWidgets('runs a search and renders result cards', (tester) async {
    final api = FakeSearchApi();
    final controller = SearchResultsController(api: api);

    await tester.pumpWidget(
      MaterialApp(
        home: Scaffold(
          body: SearchPage(controller: controller, onOpenAlbum: (_) {}),
        ),
      ),
    );

    await tester.enterText(find.byType(TextField), '全彩');
    await tester.tap(find.text('搜索'));
    await tester.pump(); // loading
    await tester.pump(); // loaded

    expect(api.queries.single.query, '全彩');
    expect(find.text('搜索结果'), findsOneWidget);
    expect(find.text('JM123'), findsOneWidget);
  });

  testWidgets('tapping a result invokes onOpenAlbum with its id',
      (tester) async {
    final controller = SearchResultsController(api: FakeSearchApi());
    String? opened;

    await tester.pumpWidget(
      MaterialApp(
        home: Scaffold(
          body: SearchPage(
            controller: controller,
            onOpenAlbum: (id) => opened = id,
          ),
        ),
      ),
    );

    await tester.enterText(find.byType(TextField), '全彩');
    await tester.tap(find.text('搜索'));
    await tester.pump();
    await tester.pump();

    await tester.tap(find.text('搜索结果'));
    await tester.pump();

    expect(opened, '123');
  });

  testWidgets('shows an empty hint when there are no results', (tester) async {
    final api = FakeSearchApi()
      ..responder = (query, page) => SearchResultPage(
            query: query,
            page: page,
            total: 0,
            pageCount: 1,
            results: const [],
          );
    final controller = SearchResultsController(api: api);

    await tester.pumpWidget(
      MaterialApp(
        home: Scaffold(
          body: SearchPage(controller: controller, onOpenAlbum: (_) {}),
        ),
      ),
    );

    await tester.enterText(find.byType(TextField), 'zzz');
    await tester.tap(find.text('搜索'));
    await tester.pump();
    await tester.pump();

    expect(find.text('没有找到相关本子'), findsOneWidget);
  });
}
