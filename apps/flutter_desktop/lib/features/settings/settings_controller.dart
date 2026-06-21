import 'package:flutter/foundation.dart';

import 'models.dart';

abstract class SettingsApi {
  Future<WorkerSettings> getSettings();
  Future<WorkerSettings> updateSettings({
    String? downloadDir,
    String? defaultOutputFormat,
    int? maxConcurrentDownloads,
    int? imageThreads,
    String? imageFormat,
    bool? defaultMerge,
  });
}

enum SettingsStatus {
  idle,
  loading,
  loaded,
  failed,
}

class SettingsController extends ChangeNotifier {
  SettingsController({required SettingsApi api}) : _api = api;

  final SettingsApi _api;

  SettingsStatus status = SettingsStatus.idle;
  WorkerSettings? settings;
  String errorMessage = '';
  bool saving = false;

  Future<void> load() async {
    status = SettingsStatus.loading;
    errorMessage = '';
    notifyListeners();
    try {
      settings = await _api.getSettings();
      status = SettingsStatus.loaded;
    } catch (error) {
      status = SettingsStatus.failed;
      errorMessage = error.toString();
    }
    notifyListeners();
  }

  /// 持久化已修改的设置。成功时返回 true，便于页面给出确认提示。
  /// 失败时保留之前的值不变。
  Future<bool> save({
    String? downloadDir,
    String? defaultOutputFormat,
    int? maxConcurrentDownloads,
    int? imageThreads,
    String? imageFormat,
    bool? defaultMerge,
  }) async {
    saving = true;
    errorMessage = '';
    notifyListeners();
    try {
      settings = await _api.updateSettings(
        downloadDir: downloadDir,
        defaultOutputFormat: defaultOutputFormat,
        maxConcurrentDownloads: maxConcurrentDownloads,
        imageThreads: imageThreads,
        imageFormat: imageFormat,
        defaultMerge: defaultMerge,
      );
      status = SettingsStatus.loaded;
      saving = false;
      notifyListeners();
      return true;
    } catch (error) {
      errorMessage = error.toString();
      saving = false;
      notifyListeners();
      return false;
    }
  }
}
