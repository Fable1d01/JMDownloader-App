import 'package:jmdownloader_app/features/album_detail/models.dart';
import 'package:jmdownloader_app/features/download/download_controller.dart';

/// 用于 widget 测试的极简 [DownloadApi]：记录调用，并返回一个
/// 终态 task，使 controller 永远不会启动轮询定时器。
class FakeDownloadApi implements DownloadApi {
  final List<
      ({
        String albumId,
        List<String> photoIds,
        String output,
        bool? merge,
      })> created = [];
  final List<String> cancelled = [];
  final List<String> retried = [];
  final List<String> deleted = [];
  bool cleared = false;
  List<DownloadTask> history = const [];

  /// 设置后，下一次 cancel/retry 调用会抛出一次该错误，然后清空。
  /// 让测试可以走通 controller 的失败处理路径。
  String? failNext;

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
    bool? merge,
  }) async {
    created.add((
      albumId: albumId,
      photoIds: photoIds,
      output: output,
      merge: merge,
    ));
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
    _maybeFail();
    cancelled.add(taskId);
    return _task('123', const [], 'cancelled');
  }

  @override
  Future<DownloadTask> retryDownload(String taskId) async {
    _maybeFail();
    retried.add(taskId);
    return _task('123', const [], 'queued');
  }

  void _maybeFail() {
    final error = failNext;
    if (error != null) {
      failNext = null;
      throw Exception(error);
    }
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