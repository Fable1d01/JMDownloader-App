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

  /// Relative path (from the app executable's directory) of the bundled,
  /// frozen worker shipped in packaged builds. PyInstaller produces this as a
  /// standalone executable that needs no Python install on the user's machine.
  static String get _packagedWorkerRelative {
    final exe = Platform.isWindows ? 'jm_worker.exe' : 'jm_worker';
    return ['worker', exe].join(Platform.pathSeparator);
  }

  /// Resolves the launch configuration, preferring a packaged worker and
  /// falling back to the development virtualenv.
  ///
  /// In a packaged build the frozen worker sits at `worker/jm_worker(.exe)`
  /// next to the app executable; that is checked first. Otherwise the running
  /// executable's directory and the current working directory are each walked
  /// upwards until a directory containing `services/jm_worker/.venv/<interpreter>`
  /// is found (the development layout). Throws [WorkerLaunchException] when
  /// neither is present.
  factory WorkerLaunchConfig.resolve() {
    // 1. Packaged worker next to the app executable.
    final exeDir = File(Platform.resolvedExecutable).parent;
    final packagedWorker = File(
      '${exeDir.path}${Platform.pathSeparator}$_packagedWorkerRelative',
    );
    if (packagedWorker.existsSync()) {
      return WorkerLaunchConfig(
        executable: packagedWorker.path,
        arguments: const [],
        workingDirectory: packagedWorker.parent.path,
      );
    }

    // 2. Development virtualenv discovered by walking up from the executable
    //    directory and the current working directory.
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
