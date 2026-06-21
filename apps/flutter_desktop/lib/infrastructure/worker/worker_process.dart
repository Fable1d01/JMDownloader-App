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

    // worker 会先输出一行 JSON 启动信息，之后可能继续往
    // stdout/stderr 写入（例如依赖库的日志）。在 worker 的整个生命周期里
    // 我们必须持续排空这两个管道：如果没人读取，操作系统的管道
    // 缓冲区（Windows 上约 64KB）会被填满，下一次写入就会永久阻塞 worker
    // 线程，导致后续每个请求都挂起。所以这里用 listen 监听，而不是用
    // `.first`，后者会取消订阅、停止排空。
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
        // 后续的行会被有意丢弃；排空管道才是重点。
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
    // stderr 同样要排空，免得话痨般的依赖库在它上面也被阻塞。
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
