import 'dart:ui' show AppExitResponse;

import 'package:flutter/material.dart';

import 'app/app_shell.dart';
import 'features/album_detail/album_detail_controller.dart';
import 'features/download/download_controller.dart';
import 'features/search/search_controller.dart';
import 'features/settings/settings_controller.dart';
import 'infrastructure/worker/worker_api_client.dart';
import 'infrastructure/worker/worker_launch_config.dart';
import 'infrastructure/worker/worker_process.dart';

void main() {
  runApp(const JmHelperBootstrap());
}

class JmHelperBootstrap extends StatefulWidget {
  const JmHelperBootstrap({super.key});

  @override
  State<JmHelperBootstrap> createState() => _JmHelperBootstrapState();
}

class _JmHelperBootstrapState extends State<JmHelperBootstrap> {
  late final WorkerProcessController _workerProcess;
  late final Future<WorkerApiClient> _clientFuture;
  AppLifecycleListener? _lifecycleListener;

  @override
  void initState() {
    super.initState();
    final launch = WorkerLaunchConfig.resolve();
    _workerProcess = WorkerProcessController(
      executable: launch.executable,
      arguments: launch.arguments,
      workingDirectory: launch.workingDirectory,
    );
    // Stop the worker the moment the app is told to exit or is detached. The
    // root widget's dispose() is not reliably called when a desktop window
    // closes, so this listener — not dispose — is the primary fast-path kill.
    // The worker also watches its stdin and exits on its own if this never
    // fires (crash/force-kill), so it can never linger as an orphan.
    _lifecycleListener = AppLifecycleListener(
      onExitRequested: _onExitRequested,
      onDetach: _workerProcess.stop,
    );
    _clientFuture = _startWorker();
  }

  Future<AppExitResponse> _onExitRequested() async {
    _workerProcess.stop();
    return AppExitResponse.exit;
  }

  Future<WorkerApiClient> _startWorker() async {
    final startup = await _workerProcess.start();
    final client = WorkerApiClient(baseUrl: startup.baseUrl);
    final healthy = await client.health();
    if (!healthy) {
      throw StateError('Worker health check failed');
    }
    return client;
  }

  @override
  void dispose() {
    _lifecycleListener?.dispose();
    _workerProcess.stop();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return FutureBuilder<WorkerApiClient>(
      future: _clientFuture,
      builder: (context, snapshot) {
        if (snapshot.hasError) {
          return MaterialApp(
            title: 'JM Helper',
            theme: ThemeData(useMaterial3: true),
            home: Scaffold(
              body: Center(
                child: Text('Worker 启动失败：${snapshot.error}'),
              ),
            ),
          );
        }
        if (!snapshot.hasData) {
          return MaterialApp(
            title: 'JM Helper',
            theme: ThemeData(useMaterial3: true),
            home: const Scaffold(
              body: Center(child: CircularProgressIndicator()),
            ),
          );
        }
        return JmHelperApp(apiClient: snapshot.data!);
      },
    );
  }
}

class JmHelperApp extends StatefulWidget {
  const JmHelperApp({super.key, required this.apiClient});

  final WorkerApiClient apiClient;

  @override
  State<JmHelperApp> createState() => _JmHelperAppState();
}

class _JmHelperAppState extends State<JmHelperApp> {
  late final AlbumDetailController _albumDetailController;
  late final DownloadController _downloadController;
  late final SearchResultsController _searchController;
  late final SettingsController _settingsController;

  @override
  void initState() {
    super.initState();
    _albumDetailController = AlbumDetailController(api: widget.apiClient);
    _downloadController = DownloadController(api: widget.apiClient);
    _searchController = SearchResultsController(api: widget.apiClient);
    _settingsController = SettingsController(api: widget.apiClient);
    // Populate the queue with persisted history and resume active tasks.
    _downloadController.loadHistory();
    // Load settings up front so the saved default format is ready for the
    // ID Detail dropdown before the user visits the Settings page.
    _settingsController.load();
  }

  @override
  void dispose() {
    _albumDetailController.dispose();
    _downloadController.dispose();
    _searchController.dispose();
    _settingsController.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'JM Helper',
      theme: ThemeData(
        colorScheme: ColorScheme.fromSeed(seedColor: Colors.teal),
        useMaterial3: true,
      ),
      home: AppShell(
        albumDetailController: _albumDetailController,
        downloadController: _downloadController,
        searchController: _searchController,
        settingsController: _settingsController,
      ),
    );
  }
}
