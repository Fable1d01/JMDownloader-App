import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:jmdownloader_app/features/favorites/favorites_controller.dart';
import 'package:jmdownloader_app/features/favorites/favorites_page.dart';
import 'package:jmdownloader_app/features/favorites/models.dart';

import 'support/fake_auth_api.dart';

Future<void> _pumpFavorites(
  WidgetTester tester,
  FavoritesController controller, {
  ValueChanged<String>? onOpenAlbum,
}) async {
  await tester.pumpWidget(
    MaterialApp(
      home: Scaffold(
        body: FavoritesPageView(
          controller: controller,
          onOpenAlbum: onOpenAlbum ?? (_) {},
        ),
      ),
    ),
  );
}

void main() {
  testWidgets('shows the login form when logged out', (tester) async {
    final controller = FavoritesController(api: FakeAuthApi());

    await _pumpFavorites(tester, controller);
    await tester.pumpAndSettle();

    expect(find.text('登录禁漫账号查看收藏'), findsOneWidget);
    expect(find.widgetWithText(FilledButton, '登录'), findsOneWidget);
  });

  testWidgets('logging in loads and renders favorites', (tester) async {
    final api = FakeAuthApi();
    final controller = FavoritesController(api: api);

    await _pumpFavorites(tester, controller);
    await tester.pumpAndSettle();

    await tester.enterText(find.widgetWithText(TextField, '用户名'), 'alice');
    await tester.enterText(find.widgetWithText(TextField, '密码'), 'secret');
    await tester.tap(find.widgetWithText(FilledButton, '登录'));
    await tester.pumpAndSettle();

    expect(api.logins.single.username, 'alice');
    expect(api.logins.single.password, 'secret');
    expect(find.text('alice 的收藏'), findsOneWidget);
    expect(find.text('收藏的本子'), findsOneWidget);
    expect(find.text('JM123'), findsOneWidget);
  });

  testWidgets('failed login shows the error and stays on the form',
      (tester) async {
    final api = FakeAuthApi()..loginError = Exception('登录失败');
    final controller = FavoritesController(api: api);

    await _pumpFavorites(tester, controller);
    await tester.pumpAndSettle();

    await tester.enterText(find.widgetWithText(TextField, '用户名'), 'alice');
    await tester.enterText(find.widgetWithText(TextField, '密码'), 'bad');
    await tester.tap(find.widgetWithText(FilledButton, '登录'));
    await tester.pumpAndSettle();

    expect(find.text('登录禁漫账号查看收藏'), findsOneWidget);
    expect(find.textContaining('登录失败'), findsOneWidget);
  });

  testWidgets('a persisted session skips the login form', (tester) async {
    final api = FakeAuthApi()
      ..current = const AuthStatus(loggedIn: true, username: 'alice');
    final controller = FavoritesController(api: api);

    await _pumpFavorites(tester, controller);
    await tester.pumpAndSettle();

    expect(find.text('登录禁漫账号查看收藏'), findsNothing);
    expect(find.text('alice 的收藏'), findsOneWidget);
    expect(find.text('收藏的本子'), findsOneWidget);
  });

  testWidgets('tapping a favorite opens its album', (tester) async {
    final api = FakeAuthApi()
      ..current = const AuthStatus(loggedIn: true, username: 'alice');
    final controller = FavoritesController(api: api);
    String? opened;

    await _pumpFavorites(tester, controller, onOpenAlbum: (id) => opened = id);
    await tester.pumpAndSettle();

    await tester.tap(find.text('收藏的本子'));
    await tester.pump();

    expect(opened, '123');
  });

  testWidgets('logout returns to the login form', (tester) async {
    final api = FakeAuthApi()
      ..current = const AuthStatus(loggedIn: true, username: 'alice');
    final controller = FavoritesController(api: api);

    await _pumpFavorites(tester, controller);
    await tester.pumpAndSettle();

    await tester.tap(find.text('退出登录'));
    await tester.pumpAndSettle();

    expect(find.text('登录禁漫账号查看收藏'), findsOneWidget);
  });
}