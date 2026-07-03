import 'dart:ui' show AppExitResponse;

import 'package:flutter/material.dart';

import 'app/app_shell.dart';
import 'features/album_detail/album_detail_controller.dart';
import 'features/download/download_controller.dart';
import 'features/favorites/favorites_controller.dart';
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
    // app 一被通知退出或进入 detached 状态，就立刻停掉 worker。
    // 桌面窗口关闭时，根 widget 的 dispose() 不一定会被可靠调用，
    // 所以这个 listener（而非 dispose）才是主要的快速终止路径。
    // worker 同时也会盯着自己的 stdin，万一这里从未触发（崩溃/强杀），
    // 它也会自行退出，绝不会残留成孤儿进程。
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
            title: 'JMDownloader',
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
            title: 'JMDownloader',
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
  late final FavoritesController _favoritesController;
  late final SearchResultsController _searchController;
  late final SettingsController _settingsController;

  @override
  void initState() {
    super.initState();
    _albumDetailController = AlbumDetailController(api: widget.apiClient);
    _downloadController = DownloadController(api: widget.apiClient);
    _favoritesController = FavoritesController(api: widget.apiClient);
    _searchController = SearchResultsController(api: widget.apiClient);
    _settingsController = SettingsController(api: widget.apiClient);
    // 用已持久化的历史填充队列，并恢复进行中的任务。
    _downloadController.loadHistory();
    // 提前加载设置，这样在用户打开设置页之前，
    // 已保存的默认格式就已经准备好供详情页下拉框使用。
    _settingsController.load();
  }

  @override
  void dispose() {
    _albumDetailController.dispose();
    _downloadController.dispose();
    _favoritesController.dispose();
    _searchController.dispose();
    _settingsController.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'JMDownloader',
      theme: ThemeData(
        colorScheme: ColorScheme.fromSeed(seedColor: Colors.teal),
        useMaterial3: true,
      ),
      home: AppShell(
        albumDetailController: _albumDetailController,
        downloadController: _downloadController,
        favoritesController: _favoritesController,
        searchController: _searchController,
        settingsController: _settingsController,
      ),
    );
  }
}
