"""CSV Guard: a strict, small CSV parser used for a testing project."""

from .parser import CSVParseError, parse_csv

__all__ = ["CSVParseError", "parse_csv"]
