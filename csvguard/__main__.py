"""Command-line interface for ``python -m csvguard``."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .parser import CSVParseError, parse_csv

EXIT_OK = 0
EXIT_INPUT_ERROR = 2


def read_source(file_name: str | None) -> str:
    """Return the decoded CSV text from a file or from standard input.

    Both sources are read as bytes and decoded the same way (strict UTF-8,
    an optional leading byte-order mark removed), so the result does not
    depend on the terminal locale or on how the data reached the program.
    """
    if file_name:
        raw = Path(file_name).read_bytes()
    else:
        raw = sys.stdin.buffer.read()
    return raw.decode("utf-8-sig")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="csvguard",
        description="Parse strict CSV and print rows as a JSON array.",
    )
    parser.add_argument(
        "file",
        nargs="?",
        help="UTF-8 CSV file; reads standard input when omitted",
    )
    parser.add_argument(
        "--compact",
        action="store_true",
        help="print JSON on one line instead of indented output",
    )
    args = parser.parse_args(argv)

    try:
        records = parse_csv(read_source(args.file))
    except (OSError, UnicodeError, CSVParseError) as exc:
        print(f"csvguard: {exc}", file=sys.stderr)
        return EXIT_INPUT_ERROR

    indent = None if args.compact else 2
    output = json.dumps(records, ensure_ascii=False, indent=indent) + "\n"
    # Always emit UTF-8, independent of the terminal locale.
    sys.stdout.buffer.write(output.encode("utf-8"))
    sys.stdout.flush()
    return EXIT_OK


if __name__ == "__main__":
    raise SystemExit(main())
