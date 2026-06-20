import 'package:flutter_desktop/features/settings/models.dart';
import 'package:flutter_desktop/features/settings/settings_controller.dart';

/// Minimal [SettingsApi] for widget tests: serves a fixed settings snapshot
/// and records updates.
class FakeSettingsApi implements SettingsApi {
  WorkerSettings current = const WorkerSettings(
    downloadDir: r'D:\JMDownload\downloads',
    defaultOutputFormat: 'images',
    maxConcurrentDownloads: 3,
    imageThreads: 30,
  );
  final List<
      ({
        String? downloadDir,
        String? defaultOutputFormat,
        int? maxConcurrentDownloads,
        int? imageThreads,
      })> updates = [];

  @override
  Future<WorkerSettings> getSettings() async => current;

  @override
  Future<WorkerSettings> updateSettings({
    String? downloadDir,
    String? defaultOutputFormat,
    int? maxConcurrentDownloads,
    int? imageThreads,
  }) async {
    updates.add((
      downloadDir: downloadDir,
      defaultOutputFormat: defaultOutputFormat,
      maxConcurrentDownloads: maxConcurrentDownloads,
      imageThreads: imageThreads,
    ));
    current = WorkerSettings(
      downloadDir: downloadDir ?? current.downloadDir,
      defaultOutputFormat: defaultOutputFormat ?? current.defaultOutputFormat,
      maxConcurrentDownloads:
          maxConcurrentDownloads ?? current.maxConcurrentDownloads,
      imageThreads: imageThreads ?? current.imageThreads,
    );
    return current;
  }
}
