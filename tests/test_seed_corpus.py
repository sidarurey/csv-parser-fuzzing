"""Checks on the reviewed LLM seed corpus (the input side of the AI element).

These tests keep the corpus honest: kept seeds must match the written rules,
rejected seeds must really contradict them, and every decision needs a reason.
"""

import json
from pathlib import Path

import pytest

from csvguard import CSVParseError, parse_csv

pytestmark = pytest.mark.unit

SEEDS = json.loads(
    (Path(__file__).parents[1] / "ai" / "seed_corpus.json").read_text(encoding="utf-8")
)["seeds"]
KEPT = [s for s in SEEDS if s["decision"] == "kept"]
REJECTED = [s for s in SEEDS if s["decision"] == "rejected"]


def test_corpus_has_reviewed_decisions_for_every_seed():
    assert len(SEEDS) == 41
    assert (len(KEPT), len(REJECTED)) == (38, 3)
    for seed in SEEDS:
        assert seed["decision"] in {"kept", "rejected"}, seed["name"]
        assert seed["review"].strip(), f"{seed['name']} has no review reason"
        assert ("expected" in seed) != ("expected_error" in seed), seed["name"]


@pytest.mark.parametrize("seed", KEPT, ids=[s["name"] for s in KEPT])
def test_kept_seed_matches_reviewed_expectation(seed):
    if "expected_error" in seed:
        with pytest.raises(CSVParseError, match=seed["expected_error"]):
            parse_csv(seed["input"])
    else:
        assert parse_csv(seed["input"]) == seed["expected"]


@pytest.mark.parametrize("seed", REJECTED, ids=[s["name"] for s in REJECTED])
def test_rejected_seed_expectation_really_contradicts_the_rules(seed):
    """The LLM's answer is wrong, and the stored correct answer is right."""
    if "correct_error" in seed:
        with pytest.raises(CSVParseError, match=seed["correct_error"]):
            parse_csv(seed["input"])
    else:
        actual = parse_csv(seed["input"])
        assert actual != seed["expected"]
        assert actual == seed["correct_expected"]
