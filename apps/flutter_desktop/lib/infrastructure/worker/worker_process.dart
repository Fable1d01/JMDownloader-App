import 'dart:async';
import 'dart:convert';
import 'dart:io';

class WorkerStartup {
  const WorkerStartup({
    required this.host,
    required this.port,
    required this.baseUrl,
  });

  final String host;
  final int port;
  final String baseUrl;

  factory WorkerStartup.fromStdoutLine(String line) {
    try {
      final decoded = jsonDecode(line) as Map<String, Object?>;
      if (decoded['type'] != 'worker-started') {
        throw const FormatException('unexpected startup type');
      }
      return WorkerStartup(
        host: decoded['host'] as String,
        port: decoded['port'] as int,
        baseUrl: decoded['base_url'] as String,
      );
    } catch (error) {
      throw WorkerStartupException('无法解析 worker 启动信息：$line');
    }
  }
}

class WorkerStartupException implements Exception {
  const WorkerStartupException(this.message);

  final String message;

  @override
  String toString() => message;
}

class WorkerProcessController {
  WorkerProcessController({
    required this.executable,
    required this.arguments,
    this.workingDirectory,
    this.environment,
  });

  final String executable;
  final List<String> arguments;
  final String? workingDirectory;
  final Map<String, String>? environment;
  Process? _process;
  StreamSubscription<String>? _stdoutSub;
  StreamSubscription<List<int>>? _stderrSub;

  Future<WorkerStartup> start() async {
    final process = await Process.start(
      executable,
      arguments,
      workingDirectory: workingDirectory,
      environment: environment,
    );
    _process = process;

    // The worker emits one JSON startup line, then may keep writing to
    // stdout/stderr (e.g. dependency logging). We must keep draining both
    // pipes for the worker's lifetime: if nobody reads them, the OS pipe
    // buffer (~64KB on Windows) fills up and the next write blocks the worker
    // thread forever, hanging every subsequent request. So we listen instead
    // of using `.first`, which would cancel the subscription and stop draining.
    final startupCompleter = Completer<WorkerStartup>();
    _stdoutSub = process.stdout
        .transform(utf8.decoder)
        .transform(const LineSplitter())
        .listen(
      (line) {
        if (!startupCompleter.isCompleted) {
          try {
            startupCompleter.complete(WorkerStartup.fromStdoutLine(line));
          } catch (error) {
            startupCompleter.completeError(error);
          }
        }
        // Subsequent lines are intentionally discarded; draining is the point.
      },
      onError: (Object error) {
        if (!startupCompleter.isCompleted) {
          startupCompleter.completeError(error);
        }
      },
      onDone: () {
        if (!startupCompleter.isCompleted) {
          startupCompleter.completeError(
            const WorkerStartupException('worker 在输出启动信息前退出了。'),
          );
        }
      },
    );
    // Drain stderr too so a chatty dependency cannot block on it either.
    _stderrSub = process.stderr.listen((_) {});

    return startupCompleter.future;
  }

  void stop() {
    _stdoutSub?.cancel();
    _stdoutSub = null;
    _stderrSub?.cancel();
    _stderrSub = null;
    _process?.kill();
    _process = null;
  }
}
