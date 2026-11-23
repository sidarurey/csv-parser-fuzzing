"""Property tests use generated values plus the reviewed AI seed corpus."""

import csv
import io
import json
from pathlib import Path

from hypothesis import given, settings, strategies as st

from csvguard import CSVParseError, parse_csv


CORPUS = json.loads(
    (Path(__file__).parents[1] / "ai" / "seed_corpus.json").read_text(
        encoding="utf-8"
    )
)
AI_SEED_INPUTS = [
    seed["input"] for seed in CORPUS["seeds"] if seed["decision"] == "kept"
]


@st.composite
def csv_tables(draw):
    """Generate non-empty tables, including cells with CSV-special characters."""
    cell = st.text(max_size=16)
    return draw(
        st.lists(
            st.lists(cell, min_size=1, max_size=5), min_size=1, max_size=6
        )
    )


@settings(max_examples=100, derandomize=True, database=None, deadline=None)
@given(rows=csv_tables())
def test_round_trip_generated_tables_match_stdlib_csv(rows):
    output = io.StringIO(newline="")
    writer = csv.writer(output, lineterminator="\n")
    writer.writerows(rows)
    source = output.getvalue()

    assert parse_csv(source) == rows
    assert list(csv.reader(io.StringIO(source, newline=""), strict=True)) == rows


FUZZ_INPUTS = st.one_of(
    st.sampled_from(AI_SEED_INPUTS),
    st.text(max_size=120),
)


@settings(max_examples=200, derandomize=True, database=None, deadline=None)
@given(source=FUZZ_INPUTS)
def test_ai_seeded_and_arbitrary_text_never_breaks_parser_contract(source):
    try:
        rows = parse_csv(source)
    except CSVParseError:
        return

    assert isinstance(rows, list)
    assert all(isinstance(row, list) for row in rows)
    assert all(isinstance(cell, str) for row in rows for cell in row)
