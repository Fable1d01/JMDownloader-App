import 'dart:async';

import 'package:flutter/foundation.dart';

import '../album_detail/models.dart';

abstract class DownloadApi {
  Future<DownloadTask> createDownload(
    String albumId,
    List<String> photoIds, {
    String output,
    bool? merge,
  });
  Future<DownloadTask> getDownload(String taskId);
  Future<List<DownloadTask>> listDownloads();
  Future<DownloadTask> cancelDownload(String taskId);
  Future<DownloadTask> retryDownload(String taskId);
  Future<void> deleteDownload(String taskId);
  Future<List<String>> clearHistory();
}

/// 持有下载任务列表，并轮询 worker 获取进度，直到
/// 每个任务进入终态。
class DownloadController extends ChangeNotifier {
  DownloadController({
    required DownloadApi api,
    this.pollInterval = const Duration(seconds: 1),
  }) : _api = api;

  final DownloadApi _api;
  final Duration pollInterval;

  final List<DownloadTask> _tasks = [];
  final Map<String, Timer> _pollers = {};
  String lastError = '';

  List<DownloadTask> get tasks => List.unmodifiable(_tasks);

  /// 仍在排队或运行中的任务；显示在队列页。
  List<DownloadTask> get activeTasks =>
      _tasks.where((t) => !t.isTerminal).toList(growable: false);

  /// 已结束的任务（已完成/失败/已取消）；显示在历史页。
  List<DownloadTask> get historyTasks =>
      _tasks.where((t) => t.isTerminal).toList(growable: false);

  /// 从 worker 加载已持久化的任务历史，并对仍处于活动状态的任务
  /// 恢复轮询。worker 就绪后调用一次。
  Future<void> loadHistory() async {
    try {
      final tasks = await _api.listDownloads();
      _tasks
        ..clear()
        ..addAll(tasks);
      for (final task in tasks) {
        if (!task.isTerminal) {
          _startPolling(task.taskId);
        }
      }
      notifyListeners();
    } catch (error) {
      lastError = error.toString();
      notifyListeners();
    }
  }

  Future<void> startDownload(
    String albumId, {
    List<String> photoIds = const [],
    String output = 'images',
    bool? merge,
  }) async {
    lastError = '';
    try {
      final task = await _api.createDownload(
        albumId,
        photoIds,
        output: output,
        merge: merge,
      );
      _tasks.insert(0, task);
      notifyListeners();
      if (!task.isTerminal) {
        _startPolling(task.taskId);
      }
    } catch (error) {
      lastError = error.toString();
      notifyListeners();
    }
  }

  Future<void> cancel(String taskId) async {
    lastError = '';
    try {
      _replace(await _api.cancelDownload(taskId));
    } catch (error) {
      lastError = error.toString();
      notifyListeners();
    }
  }

  Future<void> retry(String taskId) async {
    lastError = '';
    try {
      final task = await _api.retryDownload(taskId);
      _replace(task);
      if (!task.isTerminal) {
        _startPolling(task.taskId);
      }
    } catch (error) {
      lastError = error.toString();
      notifyListeners();
    }
  }

  /// 重新执行一个已结束的任务。失败/已取消的任务通过 retry 原地恢复；
  /// 已完成的任务会作为全新下载重新入队，因为 worker 只允许重试
  /// 失败或已取消的任务。
  Future<void> redownload(DownloadTask task) async {
    if (task.status == 'failed' || task.status == 'cancelled') {
      await retry(task.taskId);
    } else {
      await startDownload(
        task.albumId,
        photoIds: task.photoIds,
        output: task.outputFormat,
        merge: task.merge,
      );
    }
  }

  /// 从 worker 和本地列表中移除单个已结束的任务。worker 会拒绝删除
  /// 活动中的任务，因此任何错误都会原样透出。
  Future<void> deleteTask(String taskId) async {
    lastError = '';
    try {
      await _api.deleteDownload(taskId);
      _pollers.remove(taskId)?.cancel();
      _tasks.removeWhere((t) => t.taskId == taskId);
      notifyListeners();
    } catch (error) {
      lastError = error.toString();
      notifyListeners();
    }
  }

  /// 清空所有已结束的任务。worker 会返回它移除的 id；活动中的任务
  /// 在服务端和本地都保持不变。
  Future<void> clearHistory() async {
    lastError = '';
    try {
      final removed = (await _api.clearHistory()).toSet();
      _tasks.removeWhere((t) => removed.contains(t.taskId));
      notifyListeners();
    } catch (error) {
      lastError = error.toString();
      notifyListeners();
    }
  }

  void _startPolling(String taskId) {
    _pollers[taskId]?.cancel();
    _pollers[taskId] = Timer.periodic(pollInterval, (timer) async {
      try {
        final updated = await _api.getDownload(taskId);
        _replace(updated);
        if (updated.isTerminal) {
          timer.cancel();
          _pollers.remove(taskId);
        }
      } catch (_) {
        // 容忍瞬时错误；下一次 tick 会重试。
      }
    });
  }

  void _replace(DownloadTask task) {
    final index = _tasks.indexWhere((t) => t.taskId == task.taskId);
    if (index >= 0) {
      _tasks[index] = task;
    } else {
      _tasks.insert(0, task);
    }
    notifyListeners();
  }

  @override
  void dispose() {
    for (final timer in _pollers.values) {
      timer.cancel();
    }
    _pollers.clear();
    super.dispose();
  }
}