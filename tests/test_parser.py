"""Unit tests derived from equivalence partitions and boundary values."""

import json
from pathlib import Path

import pytest

from csvguard import CSVParseError, parse_csv


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        ("", []),
        ("single", [["single"]]),
        ("a,b,c", [["a", "b", "c"]]),
        (",b", [["", "b"]]),
        ("a,", [["a", ""]]),
        (",,", [["", "", ""]]),
        ("a,b\n1,2", [["a", "b"], ["1", "2"]]),
        ("a,b\r\n1,2\r\n", [["a", "b"], ["1", "2"]]),
        ("a,b\r1,2\r", [["a", "b"], ["1", "2"]]),
        ("\n", [[""]]),
        ("one\n\ntwo", [["one"], [""], ["two"]]),
        ('""', [[""]]),
        ('"a,b",c', [["a,b", "c"]]),
        ('"She said ""go"""', [['She said "go"']]),
        ('"first\nsecond",end', [["first\nsecond", "end"]]),
        ('"a\r\nb",c', [["a\r\nb", "c"]]),
        (" left ,right ", [[" left ", "right "]]),
        ("şehir,not\nİzmir,çağrı", [["şehir", "not"], ["İzmir", "çağrı"]]),
        ("a,b\n1,2\n", [["a", "b"], ["1", "2"]]),
    ],
)
def test_valid_classes_and_boundaries(source, expected):
    assert parse_csv(source) == expected


@pytest.mark.parametrize(
    ("source", "message", "line", "column"),
    [
        ('"unfinished', "unterminated quoted field", 1, 12),
        ("ab\ncd\"e", "quote inside an unquoted field", 2, 3),
        ('"a"x,b', "unexpected character after a closing quote", 1, 4),
        ('"a" b', "unexpected character after a closing quote", 1, 4),
        ('a,"b', "unterminated quoted field", 1, 5),
    ],
)
def test_bad_quotes_report_location(source, message, line, column):
    with pytest.raises(CSVParseError, match=message) as error:
        parse_csv(source)
    assert (error.value.line, error.value.column) == (line, column)


def test_seed_corpus_kept_examples_match_reviewed_expectations():
    corpus_path = Path(__file__).parents[1] / "ai" / "seed_corpus.json"
    corpus = json.loads(corpus_path.read_text(encoding="utf-8"))
    kept = [seed for seed in corpus["seeds"] if seed["decision"] == "kept"]
    assert len(kept) == 11
    for seed in kept:
        assert parse_csv(seed["input"]) == seed["expected"], seed["name"]


@pytest.mark.parametrize(
    "source",
    [
        'a"b,c',
        '"value" tail,next',
    ],
)
def test_rejected_seed_candidates_do_not_become_parser_expectations(source):
    with pytest.raises(CSVParseError):
        parse_csv(source)


def test_non_string_input_is_rejected_at_api_boundary():
    with pytest.raises(TypeError, match="text must be a str"):
        parse_csv(None)
