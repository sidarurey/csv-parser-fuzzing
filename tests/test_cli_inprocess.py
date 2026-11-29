"""In-process calls of csvguard.__main__.main().

tests/test_cli.py is the real integration level (it starts a subprocess), but
coverage.py cannot see inside those subprocesses here. These three tests call
main() directly with fake stdin/stdout so branch coverage of the CLI module is
measured too. They repeat decision-table rules D1, D7 and D9.
"""

import io
import sys

import pytest

from csvguard.__main__ import main

pytestmark = pytest.mark.integration


class FakeStream(io.TextIOWrapper):
    def __init__(self, data=b""):
        super().__init__(io.BytesIO(data), encoding="utf-8")


def call(monkeypatch, argv, stdin=b""):
    out = FakeStream()
    err = io.StringIO()
    monkeypatch.setattr(sys, "stdin", FakeStream(stdin))
    monkeypatch.setattr(sys, "stdout", out)
    monkeypatch.setattr(sys, "stderr", err)
    code = main(argv)
    out.flush()
    return code, out.buffer.getvalue().decode("utf-8"), err.getvalue()


def test_main_valid_stdin_with_bom(monkeypatch):
    assert call(monkeypatch, ["--compact"], b"\xef\xbb\xbfa,b\n") == (0, '[["a", "b"]]\n', "")


def test_main_malformed_csv_returns_2(monkeypatch):
    code, out, err = call(monkeypatch, [], b'"a"x')
    assert (code, out) == (2, "")
    assert "after a closing quote" in err


def test_main_file_argument_and_missing_file(monkeypatch, tmp_path):
    path = tmp_path / "x.csv"
    path.write_bytes(b"1,2\n")
    assert call(monkeypatch, ["--compact", str(path)])[:2] == (0, '[["1", "2"]]\n')
    code, out, err = call(monkeypatch, [str(tmp_path / "missing.csv")])
    assert (code, out) == (2, "") and "csvguard:" in err
