"""Unit tests for csvguard.parse_csv, grouped by test design technique.

Every case id starts with the requirement it traces to (R1-R8, see
docs/requirements.md). The full traceability matrix is docs/traceability.md.
"""

import pytest

from csvguard import CSVParseError, parse_csv

pytestmark = pytest.mark.unit


def case(req, source, expected):
    """A parametrize case whose id names the requirement it checks."""
    return pytest.param(source, expected, id=f"{req}:{source!r}")


# ---------------------------------------------------------------------------
# Technique 1: equivalence partitioning
# One representative value per valid and invalid input class.
# ---------------------------------------------------------------------------

VALID_PARTITIONS = [
    case("R6-empty-input", "", []),
    case("R1-one-unquoted-cell", "single", [["single"]]),
    case("R1-several-unquoted-cells", "a,b,c", [["a", "b", "c"]]),
    case("R4-several-records", "a,b\n1,2", [["a", "b"], ["1", "2"]]),
    case("R2-quoted-cell-with-comma", '"a,b",c', [["a,b", "c"]]),
    case("R2-quoted-cell-with-newline", '"first\nsecond",end', [["first\nsecond", "end"]]),
    case("R3-quoted-cell-with-escaped-quote", '"She said ""go"""', [['She said "go"']]),
    case("R5-whitespace-is-data", " left ,right ", [[" left ", "right "]]),
    case("R5-unicode-is-data", "şehir,not\nİzmir,çağrı", [["şehir", "not"], ["İzmir", "çağrı"]]),
    case("R5-numbers-stay-strings", "1,2.5,true", [["1", "2.5", "true"]]),
    case("R1-ragged-rows-allowed", "a,b,c\n1", [["a", "b", "c"], ["1"]]),
]


@pytest.mark.parametrize(("source", "expected"), VALID_PARTITIONS)
def test_valid_equivalence_classes(source, expected):
    assert parse_csv(source) == expected


INVALID_PARTITIONS = [
    pytest.param('a"b,c', "quote inside an unquoted field", id="R7-quote-in-unquoted-cell"),
    pytest.param('"unfinished', "unterminated quoted field", id="R7-unterminated-quote"),
    pytest.param('"a"x,b', "unexpected character after a closing quote", id="R7-text-after-closing-quote"),
]


@pytest.mark.parametrize(("source", "message"), INVALID_PARTITIONS)
def test_invalid_equivalence_classes_raise(source, message):
    with pytest.raises(CSVParseError) as error:
        parse_csv(source)
    # Exact text, not a regex search: mutmut showed that `match=` also
    # accepts a changed message such as "XXquote inside an unquoted fieldXX".
    assert str(error.value).split(" at line ")[0] == message


@pytest.mark.parametrize("value", [None, b"a,b", 42, ["a,b"]], ids=["None", "bytes", "int", "list"])
def test_R8_non_string_input_is_rejected_at_api_boundary(value):
    with pytest.raises(TypeError) as error:
        parse_csv(value)
    assert str(error.value) == "text must be a str"


# ---------------------------------------------------------------------------
# Technique 2: boundary value analysis
# Values on and next to the edges of each partition: empty vs one character,
# one vs two cells, one vs two records, separator at the start or end,
# quote at the first or last position, CR vs CRLF at the end of input.
# ---------------------------------------------------------------------------

BOUNDARIES = [
    # cell count and empty cells
    case("R1-empty-first-cell", ",b", [["", "b"]]),
    case("R1-empty-last-cell", "a,", [["a", ""]]),
    case("R1-only-separators", ",,", [["", "", ""]]),
    case("R1-one-char-cell", "x", [["x"]]),
    # record endings (R4/R6)
    case("R6-blank-line-only", "\n", [[""]]),
    case("R6-blank-line-between-records", "one\n\ntwo", [["one"], [""], ["two"]]),
    case("R6-final-LF-adds-no-record", "a,b\n1,2\n", [["a", "b"], ["1", "2"]]),
    case("R6-no-final-separator", "a,b\n1,2", [["a", "b"], ["1", "2"]]),
    case("R4-CRLF-separator", "a,b\r\n1,2\r\n", [["a", "b"], ["1", "2"]]),
    case("R4-CR-separator", "a,b\r1,2\r", [["a", "b"], ["1", "2"]]),
    case("R4-CR-as-last-character", "a\r", [["a"]]),
    case("R4-CR-CR-is-two-separators", "a\r\r", [["a"], [""]]),
    case("R4-LF-CR-is-two-separators", "a\n\rb", [["a"], [""], ["b"]]),
    # quote boundaries (R2/R3)
    case("R2-quoted-empty-cell", '""', [[""]]),
    case("R2-quoted-empty-then-comma", '"",x', [["", "x"]]),
    case("R3-cell-is-one-escaped-quote", '""""', [['"']]),
    case("R3-escaped-quote-at-start", '"""a"', [['"a']]),
    case("R2-quoted-CRLF-kept", '"a\r\nb",c', [["a\r\nb", "c"]]),
    case("R2-quoted-last-cell-then-EOF", 'a,"b"', [["a", "b"]]),
]


@pytest.mark.parametrize(("source", "expected"), BOUNDARIES)
def test_boundary_values(source, expected):
    assert parse_csv(source) == expected


ERROR_LOCATIONS = [
    # (source, message, line, column): every location is one-based
    pytest.param('"unfinished', "unterminated quoted field", 1, 12, id="R7-unterminated-reports-end"),
    pytest.param('a,"b', "unterminated quoted field", 1, 5, id="R7-unterminated-second-cell"),
    pytest.param('"""', "unterminated quoted field", 1, 4, id="R7-three-quotes-is-unterminated"),
    pytest.param('"', "unterminated quoted field", 1, 2, id="R7-single-quote-boundary"),
    pytest.param('a"', "quote inside an unquoted field", 1, 2, id="R7-quote-last-char-of-cell"),
    pytest.param('ab\ncd"e', "quote inside an unquoted field", 2, 3, id="R7-error-on-second-line"),
    pytest.param('"a"x,b', "unexpected character after a closing quote", 1, 4, id="R7-char-right-after-quote"),
    pytest.param('"a" b', "unexpected character after a closing quote", 1, 4, id="R7-space-after-quote"),
    pytest.param('"a\r\nb"x', "unexpected character after a closing quote", 2, 3, id="R7-line-count-after-quoted-CRLF"),
    pytest.param('"a\rb"x', "unexpected character after a closing quote", 2, 3, id="R7-line-count-after-quoted-CR"),
    # Added after mutation analysis: mutant M13 (wrong column after a comma at
    # the start of a cell) survived every unit test in iteration 1.
    pytest.param(',"a"x', "unexpected character after a closing quote", 1, 5, id="R7-column-after-leading-comma"),
    pytest.param('a,,b"', "quote inside an unquoted field", 1, 5, id="R7-column-after-empty-cell"),
    # Added after the mutmut run: line counting beyond line 2 and the column
    # reset after every kind of record separator.
    pytest.param('a\nb\nc"', "quote inside an unquoted field", 3, 2, id="R7-error-on-third-line"),
    pytest.param('"a\n\nb"x', "unexpected character after a closing quote", 3, 3, id="R7-third-line-inside-quotes"),
    pytest.param('"a\nb"x', "unexpected character after a closing quote", 2, 3, id="R7-line-count-after-quoted-LF"),
    pytest.param('\n"a"x', "unexpected character after a closing quote", 2, 4, id="R7-column-reset-after-blank-line"),
    pytest.param('"a"\nb"', "quote inside an unquoted field", 2, 2, id="R7-column-reset-after-quoted-record"),
    pytest.param('a\r\nbc"', "quote inside an unquoted field", 2, 3, id="R7-column-reset-after-CRLF"),
    pytest.param('ab,c"', "quote inside an unquoted field", 1, 5, id="R7-column-counts-every-char"),
    pytest.param('"a",b"', "quote inside an unquoted field", 1, 6, id="R7-column-after-quoted-cell-and-comma"),
]


@pytest.mark.parametrize(("source", "message", "line", "column"), ERROR_LOCATIONS)
def test_error_location_boundaries(source, message, line, column):
    with pytest.raises(CSVParseError) as error:
        parse_csv(source)
    assert (error.value.line, error.value.column) == (line, column)
    assert str(error.value) == f"{message} at line {line}, column {column}"


def test_R7_parse_error_is_a_value_error():
    """Callers that already catch ValueError keep working."""
    assert issubclass(CSVParseError, ValueError)
