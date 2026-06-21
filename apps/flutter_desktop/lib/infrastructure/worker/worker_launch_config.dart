import 'dart:io';

/// 描述如何启动本地的 Python worker 进程。
///
/// worker 位于本仓库的 `services/jm_worker` 下，运行在
/// 自己的 virtualenv（`services/jm_worker/.venv`）中。该 venv 已经以
/// editable 方式安装了 `jm-helper-worker` 及其全部
/// 依赖（jmcomic 等），因此启动它的解释器既不需要
/// 覆盖 `PYTHONPATH`，也不需要本仓库之外的任何路径。
class WorkerLaunchConfig {
  const WorkerLaunchConfig({
    required this.executable,
    required this.arguments,
    required this.workingDirectory,
  });

  final String executable;
  final List<String> arguments;
  final String workingDirectory;

  /// 用来运行 worker 的 venv 解释器相对路径（相对仓库根目录）。
  /// venv 也是定位仓库根目录时寻找的标记，
  /// 因此这同时充当了探测锚点。
  static String get _venvInterpreterRelative {
    final parts = ['services', 'jm_worker', '.venv'];
    if (Platform.isWindows) {
      parts.addAll(['Scripts', 'python.exe']);
    } else {
      parts.addAll(['bin', 'python']);
    }
    return parts.join(Platform.pathSeparator);
  }

  /// 打包构建中随附的、已冻结的 worker 相对路径（相对于 app 可执行文件
  /// 所在目录）。PyInstaller 会把它打包成一个独立的可执行文件，
  /// 用户机器上无需安装 Python 即可运行。
  static String get _packagedWorkerRelative {
    final exe = Platform.isWindows ? 'jm_worker.exe' : 'jm_worker';
    return ['worker', exe].join(Platform.pathSeparator);
  }

  /// 解析启动配置，优先使用打包的 worker，
  /// 否则回退到开发环境的 virtualenv。
  ///
  /// 在打包构建中，冻结的 worker 位于 app 可执行文件旁边的
  /// `worker/jm_worker(.exe)`，会被最先检查。否则会从正在运行的
  /// 可执行文件所在目录和当前工作目录分别逐层向上查找，
  /// 直到找到包含 `services/jm_worker/.venv/<interpreter>` 的目录
  /// （开发环境布局）。两者都不存在时抛出 [WorkerLaunchException]。
  factory WorkerLaunchConfig.resolve() {
    // 1. app 可执行文件旁边的打包 worker。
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

    // 2. 通过从可执行文件目录和当前工作目录
    //    逐级向上查找发现的开发用 virtualenv。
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
          break; // 这条分支已从其他候选项探索过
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
          break; // 已到达文件系统根目录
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
