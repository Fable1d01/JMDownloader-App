import 'dart:async';

import 'package:flutter/foundation.dart';

import '../album_detail/models.dart';

abstract class DownloadApi {
  Future<DownloadTask> createDownload(
    String albumId,
    List<String> photoIds, {
    String output,
  });
  Future<DownloadTask> getDownload(String taskId);
  Future<List<DownloadTask>> listDownloads();
  Future<DownloadTask> cancelDownload(String taskId);
  Future<DownloadTask> retryDownload(String taskId);
  Future<void> deleteDownload(String taskId);
  Future<List<String>> clearHistory();
}

/// Owns the list of download tasks and polls the worker for progress until
/// each task reaches a terminal state.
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

  /// Tasks still queued or running; shown on the Queue page.
  List<DownloadTask> get activeTasks =>
      _tasks.where((t) => !t.isTerminal).toList(growable: false);

  /// Tasks that have finished (completed/failed/cancelled); shown on History.
  List<DownloadTask> get historyTasks =>
      _tasks.where((t) => t.isTerminal).toList(growable: false);

  /// Loads persisted task history from the worker and resumes polling any
  /// tasks that are still active. Call once after the worker is ready.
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
  }) async {
    lastError = '';
    try {
      final task = await _api.createDownload(albumId, photoIds, output: output);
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

  /// Re-runs a finished task. A failed/cancelled task resumes in place via
  /// retry; a completed task is re-queued as a fresh download since the worker
  /// only allows retrying failed or cancelled tasks.
  Future<void> redownload(DownloadTask task) async {
    if (task.status == 'failed' || task.status == 'cancelled') {
      await retry(task.taskId);
    } else {
      await startDownload(
        task.albumId,
        photoIds: task.photoIds,
        output: task.outputFormat,
      );
    }
  }

  /// Removes a single terminal task from the worker and the local list. The
  /// worker rejects deleting an active task, so any error is surfaced as-is.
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

  /// Clears every terminal task. The worker returns the ids it removed; active
  /// tasks stay in place both server-side and locally.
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
        // Transient errors are tolerated; the next tick retries.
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