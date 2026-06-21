import 'package:flutter_test/flutter_test.dart';
import 'package:jmdownloader_app/features/album_detail/models.dart';
import 'package:jmdownloader_app/features/download/download_controller.dart';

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

    // FakeDownloadApi.clearHistory 只报告 task-1 被移除。
    await controller.clearHistory();

    expect(api.cleared, isTrue);
    expect(controller.tasks.map((t) => t.taskId), ['task-2']);
  });

  test('startDownload forwards the merge flag to the api', () async {
    final api = FakeDownloadApi();
    final controller = DownloadController(api: api);

    await controller.startDownload('123', output: 'pdf', merge: true);

    expect(api.created.single.merge, isTrue);
    expect(api.created.single.output, 'pdf');
  });

  test('redownload of a completed task re-runs with the same packaging',
      () async {
    final api = FakeDownloadApi();
    final controller = DownloadController(api: api);
    final completed = DownloadTask(
      taskId: 'task-1',
      albumId: '123',
      photoIds: const ['456'],
      status: 'completed',
      downloaded: 1,
      total: 1,
      error: '',
      outputFormat: 'zip',
      merge: true,
    );

    await controller.redownload(completed);

    expect(api.created.single.output, 'zip');
    expect(api.created.single.merge, isTrue);
    expect(api.created.single.photoIds, ['456']);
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

    // 下一次 retry 成功后必须清掉这个过期错误，避免 UI
    // 报出一个并不存在的失败。
    await controller.retry('task-1');

    expect(controller.lastError, isEmpty);
  });
}
