import 'dart:io';

import 'package:flutter_test/flutter_test.dart';
import 'package:flutter_desktop/infrastructure/worker/worker_launch_config.dart';

void main() {
  test('resolve locates the worker venv by walking up from the cwd', () {
    // Tests run with the cwd set to apps/flutter_desktop, a subdirectory of
    // the repo root. resolve() should walk upwards and find the venv that was
    // created under services/jm_worker/.venv.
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
      // The venv is an environment artifact, not committed. Skip rather than
      // fail when running on a machine that has not bootstrapped it yet.
      return;
    }

    final config = WorkerLaunchConfig.resolve();

    expect(config.executable, interpreter.path);
    expect(config.arguments, const ['-m', 'jm_worker.main']);
    expect(File(config.executable).existsSync(), isTrue);
    // The working directory must be the repo root so the worker's relative
    // data/downloads directories land in the expected place.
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
