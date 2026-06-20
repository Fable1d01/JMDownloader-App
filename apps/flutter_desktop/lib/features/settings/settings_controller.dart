import 'package:flutter/foundation.dart';

import 'models.dart';

abstract class SettingsApi {
  Future<WorkerSettings> getSettings();
  Future<WorkerSettings> updateSettings({
    String? downloadDir,
    String? defaultOutputFormat,
    int? maxConcurrentDownloads,
    int? imageThreads,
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

  /// Persists changed settings. Returns true on success so the page can show
  /// a confirmation. Leaves the prior values in place on failure.
  Future<bool> save({
    String? downloadDir,
    String? defaultOutputFormat,
    int? maxConcurrentDownloads,
    int? imageThreads,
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
