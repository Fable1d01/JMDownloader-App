import 'package:flutter_desktop/features/settings/models.dart';
import 'package:flutter_desktop/features/settings/settings_controller.dart';

/// Minimal [SettingsApi] for widget tests: serves a fixed settings snapshot
/// and records updates.
class FakeSettingsApi implements SettingsApi {
  WorkerSettings current = const WorkerSettings(
    downloadDir: r'D:\JMDownload\downloads',
    defaultOutputFormat: 'images',
  );
  final List<({String? downloadDir, String? defaultOutputFormat})> updates = [];

  @override
  Future<WorkerSettings> getSettings() async => current;

  @override
  Future<WorkerSettings> updateSettings({
    String? downloadDir,
    String? defaultOutputFormat,
  }) async {
    updates.add((downloadDir: downloadDir, defaultOutputFormat: defaultOutputFormat));
    current = WorkerSettings(
      downloadDir: downloadDir ?? current.downloadDir,
      defaultOutputFormat: defaultOutputFormat ?? current.defaultOutputFormat,
    );
    return current;
  }
}
