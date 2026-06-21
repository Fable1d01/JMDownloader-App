import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:jmdownloader_app/features/settings/settings_controller.dart';
import 'package:jmdownloader_app/features/settings/settings_page.dart';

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
    // 把默认格式切换为 PDF。
    await tester.tap(find.text('PDF'));
    await tester.pump();
    // 把图片格式切换为 JPG。
    await tester.tap(find.text('JPG'));
    await tester.pump();
    // 表单会滚动；点击前先把保存按钮带入视野。
    final saveButton = find.widgetWithText(FilledButton, '保存');
    await tester.ensureVisible(saveButton);
    await tester.tap(saveButton);
    await tester.pumpAndSettle();

    expect(api.updates.single.downloadDir, r'E:\comics');
    expect(api.updates.single.defaultOutputFormat, 'pdf');
    expect(api.updates.single.imageFormat, 'jpg');
    expect(find.text('设置已保存'), findsOneWidget);
  });

  testWidgets('saving sends the chosen packaging mode', (tester) async {
    final api = FakeSettingsApi();
    final controller = SettingsController(api: api);

    await _pumpSettings(tester, controller);
    await tester.pumpAndSettle();

    // 把打包方式从按章节切换为合并。
    final mergeSegment = find.text('合并为单个文件');
    await tester.ensureVisible(mergeSegment);
    await tester.tap(mergeSegment);
    await tester.pump();
    final saveButton = find.widgetWithText(FilledButton, '保存');
    await tester.ensureVisible(saveButton);
    await tester.tap(saveButton);
    await tester.pumpAndSettle();

    expect(api.updates.single.defaultMerge, isTrue);
  });
}
