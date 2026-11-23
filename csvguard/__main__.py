"""Command-line interface for ``python -m csvguard``."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .parser import CSVParseError, parse_csv


def main() -> int:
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
    args = parser.parse_args()

    try:
        if args.file:
            source = Path(args.file).read_text(encoding="utf-8-sig")
        else:
            source = sys.stdin.read()
        records = parse_csv(source)
    except (OSError, UnicodeError, CSVParseError) as exc:
        print(f"csvguard: {exc}", file=sys.stderr)
        return 2

    indent = None if args.compact else 2
    print(json.dumps(records, ensure_ascii=False, indent=indent))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
