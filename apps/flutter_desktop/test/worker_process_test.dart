import 'package:flutter_test/flutter_test.dart';
import 'package:jmdownloader_app/infrastructure/worker/worker_process.dart';

void main() {
  test('WorkerStartup parses worker stdout line', () {
    const line =
        '{"type":"worker-started","host":"127.0.0.1","port":52123,"base_url":"http://127.0.0.1:52123"}';

    final startup = WorkerStartup.fromStdoutLine(line);

    expect(startup.host, '127.0.0.1');
    expect(startup.port, 52123);
    expect(startup.baseUrl, 'http://127.0.0.1:52123');
  });

  test('WorkerStartup rejects unrelated stdout line', () {
    expect(
      () => WorkerStartup.fromStdoutLine('hello'),
      throwsA(isA<WorkerStartupException>()),
    );
  });
}
