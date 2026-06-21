import 'package:jmdownloader_app/features/settings/models.dart';
import 'package:jmdownloader_app/features/settings/settings_controller.dart';

/// 用于 widget 测试的极简 [SettingsApi]：提供一份固定的设置快照，
/// 并记录更新。
class FakeSettingsApi implements SettingsApi {
  WorkerSettings current = const WorkerSettings(
    downloadDir: r'D:\JMDownload\downloads',
    defaultOutputFormat: 'images',
    maxConcurrentDownloads: 3,
    imageThreads: 30,
    imageFormat: 'png',
    defaultMerge: false,
  );
  final List<
      ({
        String? downloadDir,
        String? defaultOutputFormat,
        int? maxConcurrentDownloads,
        int? imageThreads,
        String? imageFormat,
        bool? defaultMerge,
      })> updates = [];

  @override
  Future<WorkerSettings> getSettings() async => current;

  @override
  Future<WorkerSettings> updateSettings({
    String? downloadDir,
    String? defaultOutputFormat,
    int? maxConcurrentDownloads,
    int? imageThreads,
    String? imageFormat,
    bool? defaultMerge,
  }) async {
    updates.add((
      downloadDir: downloadDir,
      defaultOutputFormat: defaultOutputFormat,
      maxConcurrentDownloads: maxConcurrentDownloads,
      imageThreads: imageThreads,
      imageFormat: imageFormat,
      defaultMerge: defaultMerge,
    ));
    current = WorkerSettings(
      downloadDir: downloadDir ?? current.downloadDir,
      defaultOutputFormat: defaultOutputFormat ?? current.defaultOutputFormat,
      maxConcurrentDownloads:
          maxConcurrentDownloads ?? current.maxConcurrentDownloads,
      imageThreads: imageThreads ?? current.imageThreads,
      imageFormat: imageFormat ?? current.imageFormat,
      defaultMerge: defaultMerge ?? current.defaultMerge,
    );
    return current;
  }
}
