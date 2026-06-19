import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:flutter_desktop/features/album_detail/models.dart';
import 'package:flutter_desktop/features/download/download_controller.dart';
import 'package:flutter_desktop/features/download/history_page.dart';

import 'support/fake_download_api.dart';

DownloadTask _task(String id, String status) {
  return DownloadTask(
    taskId: id,
    albumId: '123',
    photoIds: const [],
    status: status,
    downloaded: 0,
    total: 0,
    error: '',
  );
}

Future<void> _pumpHistory(
  WidgetTester tester,
  DownloadController controller,
) async {
  await tester.pumpWidget(
    MaterialApp(home: Scaffold(body: HistoryPage(controller: controller))),
  );
}

void main() {
  testWidgets('shows only terminal tasks', (tester) async {
    final api = FakeDownloadApi()
      ..history = [
        _task('task-1', 'completed'),
        _task('task-2', 'running'),
        _task('task-3', 'failed'),
      ];
    final controller = DownloadController(api: api);
    await controller.loadHistory();

    await _pumpHistory(tester, controller);

    // running task-2 is excluded; two terminal records remain.
    expect(find.text('共 2 条记录'), findsOneWidget);

    // task-2 is running, so loadHistory started a poller; dispose cancels it
    // before the framework's pending-timer check runs.
    controller.dispose();
  });

  testWidgets('delete removes a single record', (tester) async {
    final api = FakeDownloadApi()..history = [_task('task-1', 'completed')];
    final controller = DownloadController(api: api);
    await controller.loadHistory();

    await _pumpHistory(tester, controller);
    await tester.tap(find.byTooltip('删除记录'));
    await tester.pump();

    expect(api.deleted, ['task-1']);
    expect(controller.historyTasks, isEmpty);
  });

  testWidgets('clear history asks for confirmation then clears', (tester) async {
    final api = FakeDownloadApi()..history = [_task('task-1', 'completed')];
    final controller = DownloadController(api: api);
    await controller.loadHistory();

    await _pumpHistory(tester, controller);
    await tester.tap(find.text('清空历史'));
    await tester.pumpAndSettle();
    // Confirm in the dialog.
    await tester.tap(find.widgetWithText(FilledButton, '清空'));
    await tester.pumpAndSettle();

    expect(api.cleared, isTrue);
  });
}
