import 'package:flutter_test/flutter_test.dart';
import 'package:flutter_desktop/features/album_detail/models.dart';
import 'package:flutter_desktop/features/download/download_controller.dart';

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

void main() {
  test('loadHistory populates the task list from the worker', () async {
    final api = FakeDownloadApi()
      ..history = [_task('task-2', 'completed'), _task('task-1', 'failed')];
    final controller = DownloadController(api: api);

    await controller.loadHistory();

    expect(controller.tasks.map((t) => t.taskId), ['task-2', 'task-1']);
  });

  test('retry calls the api and replaces the task in place', () async {
    final api = FakeDownloadApi()..history = [_task('task-1', 'failed')];
    final controller = DownloadController(api: api);
    await controller.loadHistory();

    await controller.retry('task-1');

    expect(api.retried, ['task-1']);
    expect(controller.tasks.single.status, 'queued');
  });

  test('deleteTask removes the task from the list', () async {
    final api = FakeDownloadApi()
      ..history = [_task('task-2', 'completed'), _task('task-1', 'failed')];
    final controller = DownloadController(api: api);
    await controller.loadHistory();

    await controller.deleteTask('task-1');

    expect(api.deleted, ['task-1']);
    expect(controller.tasks.map((t) => t.taskId), ['task-2']);
  });

  test('clearHistory removes only the ids the worker reports', () async {
    final api = FakeDownloadApi()
      ..history = [_task('task-2', 'completed'), _task('task-1', 'failed')];
    final controller = DownloadController(api: api);
    await controller.loadHistory();

    // FakeDownloadApi.clearHistory reports only task-1 was removed.
    await controller.clearHistory();

    expect(api.cleared, isTrue);
    expect(controller.tasks.map((t) => t.taskId), ['task-2']);
  });

  test('a failed action records lastError', () async {
    final api = FakeDownloadApi()..history = [_task('task-1', 'failed')];
    final controller = DownloadController(api: api);
    await controller.loadHistory();

    api.failNext = 'boom';
    await controller.retry('task-1');

    expect(controller.lastError, contains('boom'));
  });

  test('a successful action clears a stale lastError', () async {
    final api = FakeDownloadApi()..history = [_task('task-1', 'failed')];
    final controller = DownloadController(api: api);
    await controller.loadHistory();

    api.failNext = 'boom';
    await controller.retry('task-1');
    expect(controller.lastError, isNotEmpty);

    // The next retry succeeds and must wipe the stale error so the UI
    // does not report a phantom failure.
    await controller.retry('task-1');

    expect(controller.lastError, isEmpty);
  });
}
