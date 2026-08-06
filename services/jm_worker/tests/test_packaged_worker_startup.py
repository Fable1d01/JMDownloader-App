import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path


DIST_ENV = "JM_WORKER_DIST_DIR"


@unittest.skipUnless(os.environ.get(DIST_ENV), f"set {DIST_ENV} to test a frozen worker")
class PackagedWorkerStartupTest(unittest.TestCase):
    def test_starts_from_cjk_path(self):
        source = Path(os.environ[DIST_ENV]).resolve()
        executable_name = "jm_worker.exe" if os.name == "nt" else "jm_worker"
        self.assertTrue((source / executable_name).is_file(), source)

        with tempfile.TemporaryDirectory(prefix="jm_worker_中文路径_") as temp_dir:
            temp_root = Path(temp_dir)
            worker_dir = temp_root / "worker"
            shutil.copytree(source, worker_dir)

            environment = os.environ.copy()
            environment.pop("SSL_CERT_FILE", None)
            environment["JM_DATA_DIR"] = str(temp_root / "数据")
            environment["JM_DOWNLOAD_DIR"] = str(temp_root / "下载")

            process = subprocess.Popen(
                [str(worker_dir / executable_name)],
                cwd=worker_dir,
                env=environment,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                encoding="utf-8",
            )
            try:
                stdout, stderr = process.communicate(input="", timeout=20)
            except subprocess.TimeoutExpired:
                process.kill()
                stdout, stderr = process.communicate()
                self.fail(
                    f"worker startup timed out\nstdout:\n{stdout}\nstderr:\n{stderr}"
                )

            self.assertEqual(process.returncode, 0, stderr)
            output_lines = stdout.splitlines()
            self.assertTrue(output_lines, stderr)
            startup = json.loads(output_lines[0])
            self.assertEqual(startup["type"], "worker-started")
            self.assertEqual(startup["host"], "127.0.0.1")
            self.assertGreater(startup["port"], 0)


if __name__ == "__main__":
    unittest.main()
