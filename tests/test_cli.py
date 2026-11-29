"""Integration tests: run `python -m csvguard` as a real subprocess.

The CLI cases come from a decision table (docs/test_design.md, table 3) with
four conditions: input source (file / stdin), content (valid / malformed CSV /
invalid UTF-8 / missing file), leading byte-order mark, and --compact.
Requirement R9 in docs/requirements.md.
"""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.integration

ROOT = Path(__file__).parents[1]
BOM = b"\xef\xbb\xbf"


def run_cli(*args, stdin_bytes=b""):
    env = os.environ.copy()
    env["PYTHONPATH"] = str(ROOT)
    # A non-UTF-8 locale must not change the result (rule D6).
    env["LC_ALL"] = "C"
    env.pop("PYTHONIOENCODING", None)
    env.pop("PYTHONUTF8", None)
    result = subprocess.run(
        [sys.executable, "-m", "csvguard", *args],
        cwd=ROOT,
        input=stdin_bytes,
        capture_output=True,
        env=env,
        check=False,
        timeout=30,
    )
    return result.returncode, result.stdout.decode("utf-8"), result.stderr.decode("utf-8")


def write(tmp_path, data: bytes) -> str:
    path = tmp_path / "input.csv"
    path.write_bytes(data)
    return str(path)


VALID = 'şehir,note\nİzmir,"a,b"\n'.encode("utf-8")
VALID_ROWS = [["şehir", "note"], ["İzmir", "a,b"]]


# Decision table rules D1-D4: valid content, every source x BOM combination.
@pytest.mark.parametrize("source", ["file", "stdin"])
@pytest.mark.parametrize("bom", [False, True], ids=["no-BOM", "BOM"])
def test_D1_to_D4_valid_utf8_input_gives_same_rows_from_file_and_stdin(tmp_path, source, bom):
    data = (BOM if bom else b"") + VALID
    if source == "file":
        code, out, err = run_cli(write(tmp_path, data))
    else:
        code, out, err = run_cli(stdin_bytes=data)

    assert code == 0
    assert json.loads(out) == VALID_ROWS
    assert err == ""


def test_D5_compact_flag_prints_one_line():
    code, out, _ = run_cli("--compact", stdin_bytes=b'a,"b,c"\n')
    assert code == 0
    assert out == '[["a", "b,c"]]\n'


def test_D5_default_output_is_indented_json():
    code, out, _ = run_cli(stdin_bytes=b"a,b\n")
    assert code == 0
    assert out.count("\n") > 1
    assert json.loads(out) == [["a", "b"]]


def test_D6_non_ascii_output_is_utf8_even_under_C_locale():
    code, out, _ = run_cli("--compact", stdin_bytes="çağrı\n".encode("utf-8"))
    assert code == 0
    assert out == '[["çağrı"]]\n'


@pytest.mark.parametrize("source", ["file", "stdin"])
def test_D7_malformed_csv_exits_2_with_location_and_no_stdout(tmp_path, source):
    data = b'"bad"tail'
    if source == "file":
        code, out, err = run_cli(write(tmp_path, data))
    else:
        code, out, err = run_cli(stdin_bytes=data)

    assert code == 2
    assert out == ""
    assert "unexpected character after a closing quote at line 1, column 6" in err


@pytest.mark.parametrize("source", ["file", "stdin"])
def test_D8_invalid_utf8_is_rejected_not_silently_replaced(tmp_path, source):
    data = b"a,\xff\n"
    if source == "file":
        code, out, err = run_cli(write(tmp_path, data))
    else:
        code, out, err = run_cli(stdin_bytes=data)

    assert code == 2
    assert out == ""
    assert err.startswith("csvguard:") and "utf-8" in err.lower()


def test_D9_missing_file_exits_2(tmp_path):
    code, out, err = run_cli(str(tmp_path / "does-not-exist.csv"))
    assert code == 2
    assert out == ""
    assert "No such file" in err


def test_empty_stdin_prints_empty_json_array():
    code, out, _ = run_cli("--compact", stdin_bytes=b"")
    assert code == 0
    assert out == "[]\n"


def test_example_file_from_readme_parses():
    code, out, _ = run_cli("examples/contacts.csv")
    assert code == 0
    assert json.loads(out) == [["name", "note"], ["Ada", "likes, tea"]]
