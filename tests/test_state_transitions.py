"""State transition tests for the parser's four-state machine.

States (see csvguard/parser.py):
    START        at the beginning of a cell
    UNQUOTED     inside a cell that did not start with a quote
    QUOTED       inside a quoted cell
    AFTER_QUOTE  right after the closing quote of a quoted cell

Events: comma, quote, newline (LF, CR or CRLF), any other character, end of
input. The table below has one row per (state, event) pair: 20 pairs, 19
feasible transitions and one infeasible pair (AFTER_QUOTE + quote), because a
quote right after a quote is consumed in QUOTED as an escaped quote and the
machine never reaches AFTER_QUOTE with a quote as the next character.

Each test input drives the machine into the source state with as few
characters as possible and then fires exactly one event, so a failing case
points to one transition. The full diagram is in docs/test_design.md.
"""

import pytest

from csvguard import CSVParseError, parse_csv

pytestmark = pytest.mark.unit

# (transition id, input, expected rows)
VALID_TRANSITIONS = [
    ("T01 START  -comma->   START (empty cell)", ",x", [["", "x"]]),
    ("T02 START  -quote->   QUOTED", '"x"', [["x"]]),
    ("T03 START  -newline-> START (record ends)", "\nx", [[""], ["x"]]),
    ("T04 START  -other->   UNQUOTED", "x", [["x"]]),
    ("T05 START  -EOF->     done (after comma)", "x,", [["x", ""]]),
    ("T06 UNQUOTED -comma-> START", "a,b", [["a", "b"]]),
    ("T08 UNQUOTED -newline-> START", "a\nb", [["a"], ["b"]]),
    ("T09 UNQUOTED -other-> UNQUOTED", "abc,d", [["abc", "d"]]),
    ("T10 UNQUOTED -EOF->   done", "ab", [["ab"]]),
    ("T11 QUOTED -quote,quote-> QUOTED (escape)", '"a""b"', [['a"b']]),
    ("T12 QUOTED -quote->   AFTER_QUOTE", '"a"', [["a"]]),
    ("T13 QUOTED -comma->   QUOTED", '"a,b"', [["a,b"]]),
    ("T14 QUOTED -newline-> QUOTED", '"a\nb"', [["a\nb"]]),
    ("T15 QUOTED -other->   QUOTED", '"ab"', [["ab"]]),
    ("T17 AFTER_QUOTE -comma->   START", '"a",b', [["a", "b"]]),
    ("T18 AFTER_QUOTE -newline-> START", '"a"\nb', [["a"], ["b"]]),
    ("T20 AFTER_QUOTE -EOF->     done", '"a"', [["a"]]),
]


@pytest.mark.parametrize(
    ("source", "expected"),
    [pytest.param(src, exp, id=tid) for tid, src, exp in VALID_TRANSITIONS],
)
def test_valid_transition(source, expected):
    assert parse_csv(source) == expected


ERROR_TRANSITIONS = [
    ("T07 UNQUOTED -quote->  ERROR", 'a"', "quote inside an unquoted field"),
    ("T16 QUOTED -EOF->      ERROR", '"ab', "unterminated quoted field"),
    ("T19 AFTER_QUOTE -other-> ERROR", '"a"b', "unexpected character after a closing quote"),
]


@pytest.mark.parametrize(
    ("source", "message"),
    [pytest.param(src, msg, id=tid) for tid, src, msg in ERROR_TRANSITIONS],
)
def test_error_transition(source, message):
    with pytest.raises(CSVParseError, match=message):
        parse_csv(source)


def test_infeasible_transition_after_quote_then_quote():
    """AFTER_QUOTE + quote cannot happen: two quotes are an escape in QUOTED.

    '"a""' therefore stays in QUOTED (cell so far: a") and ends unterminated,
    instead of reaching AFTER_QUOTE and failing on the second quote.
    """
    with pytest.raises(CSVParseError, match="unterminated quoted field"):
        parse_csv('"a""')
    assert parse_csv('"a"""') == [['a"']]


def test_state_is_reset_after_each_record():
    """A record that ends in AFTER_QUOTE must not leak state into the next one."""
    with pytest.raises(CSVParseError, match="quote inside an unquoted field"):
        parse_csv('"a"\nb"')
    assert parse_csv('"a"\n"b"\nc') == [["a"], ["b"], ["c"]]
