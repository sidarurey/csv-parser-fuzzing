"""CLI integration tests exercise file, stdin, and error paths."""

import json
import os
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).parents[1]


def run_cli(*args, input_text=None):
    env = os.environ.copy()
    env["PYTHONPATH"] = str(ROOT)
    return subprocess.run(
        [sys.executable, "-m", "csvguard", *args],
        cwd=ROOT,
        input=input_text,
        text=True,
        capture_output=True,
        env=env,
        check=False,
    )


def test_cli_reads_utf8_file_and_prints_json(tmp_path):
    path = tmp_path / "sample.csv"
    path.write_text("şehir,note\nİzmir,\"a,b\"\n", encoding="utf-8")

    result = run_cli(str(path))

    assert result.returncode == 0
    assert json.loads(result.stdout) == [["şehir", "note"], ["İzmir", "a,b"]]
    assert result.stderr == ""


def test_cli_reads_standard_input_in_compact_mode():
    result = run_cli("--compact", input_text='a,"b,c"\n')

    assert result.returncode == 0
    assert json.loads(result.stdout) == [["a", "b,c"]]
    assert "\n" not in result.stdout.rstrip("\n")


def test_cli_reports_malformed_csv_with_nonzero_status():
    result = run_cli(input_text='"bad"tail')

    assert result.returncode == 2
    assert result.stdout == ""
    assert "unexpected character after a closing quote" in result.stderr
