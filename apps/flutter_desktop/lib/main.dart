import 'package:flutter/material.dart';

import 'app/app_shell.dart';
import 'features/album_detail/album_detail_controller.dart';
import 'features/download/download_controller.dart';
import 'infrastructure/worker/worker_api_client.dart';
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

  @override
  void initState() {
    super.initState();
    _workerProcess = WorkerProcessController(
      executable: 'python',
      arguments: const ['-m', 'jm_worker.main'],
      workingDirectory: r'D:\JMDownload\jm-helper-app',
      environment: const {
        'PYTHONPATH':
            r'services\jm_worker\src;D:\JMDownload\JMComic-Crawler-Python\src',
      },
    );
    _clientFuture = _startWorker();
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

class JmHelperApp extends StatelessWidget {
  const JmHelperApp({super.key, required this.apiClient});

  final WorkerApiClient apiClient;

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'JM Helper',
      theme: ThemeData(
        colorScheme: ColorScheme.fromSeed(seedColor: Colors.teal),
        useMaterial3: true,
      ),
      home: AppShell(
        albumDetailController: AlbumDetailController(api: apiClient),
        downloadController: DownloadController(api: apiClient),
      ),
    );
  }
}
