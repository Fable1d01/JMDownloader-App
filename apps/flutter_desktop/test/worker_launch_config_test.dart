import 'dart:io';

import 'package:flutter_test/flutter_test.dart';
import 'package:jmdownloader_app/infrastructure/worker/worker_launch_config.dart';

void main() {
  test('resolve locates the worker venv by walking up from the cwd', () {
    // 测试运行时 cwd 设为 apps/flutter_desktop，它是仓库根目录的子目录。
    // resolve() 应当向上查找并找到创建在
    // services/jm_worker/.venv 下的 venv。
    final venvName = Platform.isWindows ? 'python.exe' : 'python';
    final repoRoot = Directory.current.parent.parent;
    final interpreter = File(
      '${repoRoot.path}${Platform.pathSeparator}'
      'services${Platform.pathSeparator}jm_worker${Platform.pathSeparator}'
      '.venv${Platform.pathSeparator}'
      '${Platform.isWindows ? 'Scripts' : 'bin'}'
      '${Platform.pathSeparator}$venvName',
    );

    if (!interpreter.existsSync()) {
      // venv 是环境产物，不会被提交。在尚未初始化它的机器上运行时，
      // 选择跳过而不是失败。
      return;
    }

    final config = WorkerLaunchConfig.resolve();

    expect(config.executable, interpreter.path);
    expect(config.arguments, const ['-m', 'jm_worker.main']);
    expect(File(config.executable).existsSync(), isTrue);
    // 工作目录必须是仓库根目录，这样 worker 的相对
    // data/downloads 目录才会落在预期的位置。
    expect(
      File('${config.workingDirectory}${Platform.pathSeparator}'
              'services${Platform.pathSeparator}jm_worker'
              '${Platform.pathSeparator}.venv')
          .parent
          .existsSync(),
      isTrue,
    );
  });
}
