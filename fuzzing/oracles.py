"""Test oracles for fuzzing: they decide whether one parse result is wrong.

A fuzzer without an oracle can only find crashes. These checks let random
and LLM-seeded inputs find *wrong answers* as well:

* differential oracle -- Python's standard ``csv`` module (strict=True)
* round-trip oracle   -- serialize the parsed rows (``to_csv``) and parse again
* metamorphic oracle  -- appending one final LF must not change the result
* location oracle     -- error positions must lie inside the input
"""

from __future__ import annotations

import csv
import io
import re
import sys
from typing import Callable

from csvguard import CSVParseError

ParseFn = Callable[[str], list]

# Documented, intentional differences between csvguard and the stdlib reader.
KNOWN_DEVIATIONS = (
    "csv.reader returns [] for a blank line; csvguard returns [''] (R6).",
    "csv.reader accepts a quote inside an unquoted cell; csvguard rejects it (R7).",
    "Python 3.10 only: csv.reader rejects NUL ('line contains NUL'); csvguard treats it as data (R5).",
)

# The stdlib module itself changes between versions (found by CI on 3.10):
# NUL support in csv.reader arrived in 3.11, and csv.writer only quotes a lone
# CR (when lineterminator is LF) from 3.12. So the round-trip oracle uses the
# small, version-independent writer below instead of csv.writer.
STDLIB_READS_NUL = sys.version_info >= (3, 11)


def to_csv(rows: list[list[str]]) -> str:
    """Serialize rows by the written rules: quote any cell that contains a
    comma, quote, CR or LF (and the empty cell of a one-cell row, so it is not
    read back as a blank line), double the quotes, end each record with LF."""
    lines = []
    for row in rows:
        cells = []
        for cell in row:
            if any(ch in cell for ch in ',"\r\n') or (cell == "" and len(row) == 1):
                cell = '"' + cell.replace('"', '""') + '"'
            cells.append(cell)
        lines.append(",".join(cells) + "\n")
    return "".join(lines)


def _run(parse: ParseFn, text: str):
    try:
        return "ok", parse(text)
    except CSVParseError as error:
        return "error", error


def stdlib_reference(text: str):
    try:
        return "ok", list(csv.reader(io.StringIO(text, newline=""), strict=True))
    except csv.Error as error:
        return "error", error


def _same_rows(ours, theirs) -> bool:
    """Row-by-row equality, allowing only the blank-line deviation.

    csv.reader yields one [] per blank line where csvguard yields [''], so the
    number of rows must still match. (Iteration 1 dropped every [] and ['']
    row before comparing, which hid mutant M12; see docs/evaluation.md.)
    """
    if len(ours) != len(theirs):
        return False
    return all(a == b or (a == [""] and b == []) for a, b in zip(ours, theirs, strict=True))


def check_types(parse: ParseFn, text: str) -> None:
    status, value = _run(parse, text)
    if status == "ok":
        assert isinstance(value, list)
        assert all(isinstance(row, list) and row for row in value)
        assert all(isinstance(cell, str) for row in value for cell in row)


def check_differential(parse: ParseFn, text: str) -> None:
    ours, mine = _run(parse, text)
    ref, theirs = stdlib_reference(text)
    if ours == "error" and "quote inside an unquoted field" in str(mine):
        return  # known deviation 2
    if ours == "ok" and ref == "error" and not STDLIB_READS_NUL and "\x00" in text:
        return  # known deviation 3 (Python 3.10 csv.reader)
    assert ours == ref, f"csvguard={ours} stdlib={ref} for {text!r}"
    if ours == "ok":
        assert _same_rows(mine, theirs), f"csvguard={mine!r} stdlib={theirs!r} for {text!r}"


def check_round_trip(parse: ParseFn, text: str) -> None:
    status, rows = _run(parse, text)
    if status != "ok" or not rows:
        return
    assert parse(to_csv(rows)) == rows


def check_final_newline_is_neutral(parse: ParseFn, text: str) -> None:
    if not text or text[-1] in "\r\n":
        return
    first, rows = _run(parse, text)
    if first != "ok":
        return
    assert parse(text + "\n") == rows


def check_error_location(parse: ParseFn, text: str) -> None:
    status, error = _run(parse, text)
    if status != "error":
        return
    breaks = len(re.findall(r"\r\n|\r|\n", text))
    assert 1 <= error.line <= breaks + 1
    assert 1 <= error.column <= len(text) + 1


ALL_CHECKS = (
    check_types,
    check_differential,
    check_round_trip,
    check_final_newline_is_neutral,
    check_error_location,
)


def check_all(parse: ParseFn, text: str) -> None:
    for check in ALL_CHECKS:
        check(parse, text)
