import 'dart:io';

/// Describes how to start the local Python worker process.
///
/// The worker lives in this repository under `services/jm_worker` and runs
/// inside its own virtualenv (`services/jm_worker/.venv`). That venv has
/// `jm-helper-worker` installed editable together with all of its
/// dependencies (jmcomic, ...), so launching its interpreter needs neither a
/// `PYTHONPATH` override nor any path outside this repository.
class WorkerLaunchConfig {
  const WorkerLaunchConfig({
    required this.executable,
    required this.arguments,
    required this.workingDirectory,
  });

  final String executable;
  final List<String> arguments;
  final String workingDirectory;

  /// Relative path (from the repo root) of the venv interpreter that should
  /// run the worker. The venv is the marker we look for when locating the
  /// repo root, so this doubles as the discovery anchor.
  static String get _venvInterpreterRelative {
    final parts = ['services', 'jm_worker', '.venv'];
    if (Platform.isWindows) {
      parts.addAll(['Scripts', 'python.exe']);
    } else {
      parts.addAll(['bin', 'python']);
    }
    return parts.join(Platform.pathSeparator);
  }

  /// Resolves the launch configuration by locating the repository root at
  /// runtime instead of relying on hardcoded absolute paths.
  ///
  /// Starting points (the running executable's directory and the current
  /// working directory) are each walked upwards until a directory containing
  /// `services/jm_worker/.venv/<interpreter>` is found. Throws
  /// [WorkerLaunchException] when no such layout is found.
  factory WorkerLaunchConfig.resolve() {
    final interpreterRelative = _venvInterpreterRelative;
    final candidates = <Directory>[
      File(Platform.resolvedExecutable).parent,
      Directory.current,
    ];

    final visited = <String>{};
    for (final start in candidates) {
      Directory? dir = start;
      while (dir != null) {
        final key = dir.path;
        if (!visited.add(key)) {
          break; // already explored this branch from another candidate
        }
        final interpreter = File('${dir.path}${Platform.pathSeparator}$interpreterRelative');
        if (interpreter.existsSync()) {
          return WorkerLaunchConfig(
            executable: interpreter.path,
            arguments: const ['-m', 'jm_worker.main'],
            workingDirectory: dir.path,
          );
        }
        final parent = dir.parent;
        if (parent.path == dir.path) {
          break; // reached filesystem root
        }
        dir = parent;
      }
    }

    throw WorkerLaunchException(
      '无法定位 worker 运行环境：未在可执行文件目录或当前工作目录的任何上层找到 '
      '$interpreterRelative。请先在 services/jm_worker 下创建 venv 并安装依赖。',
    );
  }
}

class WorkerLaunchException implements Exception {
  const WorkerLaunchException(this.message);

  final String message;

  @override
  String toString() => message;
}
