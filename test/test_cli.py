import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PDF = ROOT / "test" / "二段組.pdf"


def run_cli(*args):
    return subprocess.run(  # noqa: S603 - fixed interpreter and local test inputs
        [sys.executable, ROOT / "extract.py", *args], capture_output=True
    )


class ExtractionTests(unittest.TestCase):
    def test_order(self):
        result = run_cli(PDF)
        self.assertEqual(result.returncode, 0, result.stderr)
        expected = ("あ" * 19 + "\n") * 36 + "\n" + ("い" * 19 + "\n") * 36
        self.assertEqual(result.stdout.decode(), expected)

    def test_single_column(self):
        result = run_cli(PDF, "--columns", "1")
        self.assertEqual(
            result.stdout.decode().splitlines(), ["あ" * 19 + " " + "い" * 19] * 36
        )

    def test_file_and_overwrite(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "結果.txt"
            result = run_cli(PDF, "--columns", "2", "-o", path)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stdout, b"")
            data = path.read_bytes()
            self.assertEqual(data, run_cli(PDF).stdout)
            self.assertEqual(run_cli(PDF, "--columns", "1", "-o", path).returncode, 1)
            self.assertEqual(path.read_bytes(), data)

    def test_bad_input(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "bad.pdf"
            out = path.with_suffix(".txt")
            for content in (None, b"broken"):
                if content:
                    path.write_bytes(content)
                result = run_cli(path, "-o", out)
                self.assertEqual(result.returncode, 1)
                self.assertNotIn(b"Traceback", result.stderr)
                self.assertFalse(out.exists())
