import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:flutter_desktop/features/settings/settings_controller.dart';
import 'package:flutter_desktop/features/settings/settings_page.dart';

import 'support/fake_settings_api.dart';

Future<void> _pumpSettings(
  WidgetTester tester,
  SettingsController controller,
) async {
  await tester.pumpWidget(
    MaterialApp(home: Scaffold(body: SettingsPage(controller: controller))),
  );
}

void main() {
  testWidgets('loads and shows the saved settings', (tester) async {
    final api = FakeSettingsApi();
    final controller = SettingsController(api: api);

    await _pumpSettings(tester, controller);
    await tester.pumpAndSettle();

    expect(find.text(r'D:\JMDownload\downloads'), findsOneWidget);
  });

  testWidgets('saving sends the edited dir and format', (tester) async {
    final api = FakeSettingsApi();
    final controller = SettingsController(api: api);

    await _pumpSettings(tester, controller);
    await tester.pumpAndSettle();

    await tester.enterText(find.byType(TextField), r'E:\comics');
    // Switch the default format to PDF.
    await tester.tap(find.text('PDF'));
    await tester.pump();
    await tester.tap(find.widgetWithText(FilledButton, '保存'));
    await tester.pumpAndSettle();

    expect(api.updates.single.downloadDir, r'E:\comics');
    expect(api.updates.single.defaultOutputFormat, 'pdf');
    expect(find.text('设置已保存'), findsOneWidget);
  });
}
