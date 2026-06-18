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

  Future<WorkerStartup> start() async {
    final process = await Process.start(
      executable,
      arguments,
      workingDirectory: workingDirectory,
      environment: environment,
    );
    _process = process;
    final line = await process.stdout
        .transform(utf8.decoder)
        .transform(const LineSplitter())
        .first;
    return WorkerStartup.fromStdoutLine(line);
  }

  void stop() {
    _process?.kill();
    _process = null;
  }
}
