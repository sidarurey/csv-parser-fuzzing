"""Hypothesis fuzz and property tests -- the AI element in the test suite.

Inputs come from the `llm_seeded` strategy: a reviewed LLM seed plus random
mutations (fuzzing/strategies.py). Every kept seed is also run unchanged as an
explicit @example. Oracles (fuzzing/oracles.py) decide pass/fail, so the
fuzzer can find wrong answers, not only crashes.

Settings are deterministic (derandomize=True, no example database) so the
suite gives the same result on every machine (profiles in tests/conftest.py).
Set HYPOTHESIS_PROFILE=thorough for 5,000 examples per property.
"""

import csv
import io
import re

import pytest
from hypothesis import example, given
from hypothesis import strategies as st

from csvguard import CSVParseError, parse_csv
from fuzzing import oracles
from fuzzing.strategies import csv_tables, kept_seed_inputs, llm_seeded, random_text

pytestmark = pytest.mark.fuzz

FUZZ_INPUTS = st.one_of(llm_seeded, random_text)


def with_seed_examples(test):
    """Attach every kept LLM seed as an exact Hypothesis example."""
    for seed_input in kept_seed_inputs():
        test = example(source=seed_input)(test)
    return test


@given(source=FUZZ_INPUTS)
@with_seed_examples
def test_F1_only_csv_parse_error_and_well_typed_rows(source):
    """R7/R8: no crash other than CSVParseError; rows are non-empty lists of str."""
    oracles.check_types(parse_csv, source)


@given(source=FUZZ_INPUTS)
@with_seed_examples
def test_F2_differential_against_stdlib_csv(source):
    """R1-R4, R7: same rows and same accept/reject as csv.reader(strict=True),
    except for the two documented deviations (blank lines, quote in unquoted cell)."""
    oracles.check_differential(parse_csv, source)


@given(source=FUZZ_INPUTS)
@with_seed_examples
def test_F3_round_trip_through_csv_writer(source):
    """R2/R3: rows serialized again (oracles.to_csv) parse to the same rows."""
    oracles.check_round_trip(parse_csv, source)


@given(source=FUZZ_INPUTS)
@with_seed_examples
def test_F4_metamorphic_final_newline_is_neutral(source):
    """R6: adding one final LF to accepted input does not change the rows."""
    oracles.check_final_newline_is_neutral(parse_csv, source)


@given(source=FUZZ_INPUTS)
@with_seed_examples
def test_F5_error_location_lies_inside_the_input(source):
    """R7: reported line and column are 1-based and inside the input."""
    oracles.check_error_location(parse_csv, source)


@given(rows=csv_tables())
def test_F6_generated_tables_round_trip_like_stdlib(rows):
    """R1-R3: any table serialized by the rules is parsed back exactly, and the
    stdlib reader agrees (except on NUL under Python 3.10, deviation 3)."""
    source = oracles.to_csv(rows)
    assert parse_csv(source) == rows
    if oracles.STDLIB_READS_NUL or "\x00" not in source:
        stdlib_rows = list(csv.reader(io.StringIO(source, newline=""), strict=True))
        assert [r if r != [] else [""] for r in stdlib_rows] == rows


@given(cell=st.text(st.characters(blacklist_characters=',"\r\n'), min_size=1, max_size=40))
def test_F7_plain_text_is_one_cell(cell):
    """R1/R4/R5: text without comma, quote, CR or LF is exactly one cell.

    Added after the mutmut run: a mutant that turned the letter X into a
    record separator survived every earlier test.
    """
    assert parse_csv(cell) == [[cell]]


NOT_A_QUOTE = st.text(st.characters(blacklist_characters='"'), max_size=40)


@given(content=NOT_A_QUOTE)
def test_F8_error_location_after_any_quoted_content(content):
    """R2/R7: for '"<content>"x' the error position is computed independently
    from the input: line = 1 + record breaks inside the quotes, column = position
    of x on its line. Added after the mutmut run (a mutant that counted the
    letter X as a line break inside quotes survived)."""
    parts = re.split(r"\r\n|\r|\n", content)
    line = len(parts)
    column = len(parts[-1]) + (3 if line == 1 else 2)
    with pytest.raises(CSVParseError) as error:
        parse_csv('"' + content + '"x')
    assert (error.value.line, error.value.column) == (line, column)


@given(char=st.characters(blacklist_characters=',"\r\n'))
def test_F9_any_character_after_a_closing_quote_is_rejected(char):
    """R7 (state AFTER_QUOTE + other): every character except comma, quote and
    record separators is an error at column 4 of '"a"<char>'."""
    with pytest.raises(CSVParseError) as error:
        parse_csv('"a"' + char + "b")
    assert (error.value.line, error.value.column) == (1, 4)
