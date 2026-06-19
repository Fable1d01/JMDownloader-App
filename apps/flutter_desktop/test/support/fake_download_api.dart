import 'package:flutter_desktop/features/album_detail/models.dart';
import 'package:flutter_desktop/features/download/download_controller.dart';

/// Minimal [DownloadApi] for widget tests: records calls and returns a
/// terminal task so the controller never starts a polling timer.
class FakeDownloadApi implements DownloadApi {
  final List<({String albumId, List<String> photoIds, String output})> created = [];
  final List<String> cancelled = [];
  final List<String> retried = [];
  final List<String> deleted = [];
  bool cleared = false;
  List<DownloadTask> history = const [];

  DownloadTask _task(String albumId, List<String> photoIds, String status) {
    return DownloadTask(
      taskId: 'task-1',
      albumId: albumId,
      photoIds: photoIds,
      status: status,
      downloaded: 0,
      total: 0,
      error: '',
    );
  }

  @override
  Future<DownloadTask> createDownload(
    String albumId,
    List<String> photoIds, {
    String output = 'images',
  }) async {
    created.add((albumId: albumId, photoIds: photoIds, output: output));
    return _task(albumId, photoIds, 'completed');
  }

  @override
  Future<DownloadTask> getDownload(String taskId) async {
    return _task('123', const [], 'completed');
  }

  @override
  Future<List<DownloadTask>> listDownloads() async {
    return history;
  }

  @override
  Future<DownloadTask> cancelDownload(String taskId) async {
    cancelled.add(taskId);
    return _task('123', const [], 'cancelled');
  }

  @override
  Future<DownloadTask> retryDownload(String taskId) async {
    retried.add(taskId);
    return _task('123', const [], 'queued');
  }

  @override
  Future<void> deleteDownload(String taskId) async {
    deleted.add(taskId);
  }

  @override
  Future<List<String>> clearHistory() async {
    cleared = true;
    return const ['task-1'];
  }
}