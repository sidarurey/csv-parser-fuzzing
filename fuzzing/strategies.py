"""Hypothesis input strategies for fuzzing the parser.

Four input generators are defined so they can be compared fairly
(tools/evaluate_fuzzing.py):

* ``random_text``     -- baseline 1: arbitrary Unicode text (no domain knowledge)
* ``csv_alphabet``    -- baseline 2: text over a hand-picked CSV alphabet
* ``seeds_only``      -- the reviewed LLM seeds, unchanged
* ``llm_seeded``      -- THE AI ELEMENT: an LLM seed plus 0-4 random mutations
                         (insert/delete/replace/duplicate/splice) that use
                         CSV-special characters
"""

from __future__ import annotations

import json
from pathlib import Path

from hypothesis import strategies as st

CORPUS_PATH = Path(__file__).resolve().parents[1] / "ai" / "seed_corpus.json"

# Characters that change the parser's state, plus ordinary data.
SPECIAL_TOKENS = [",", '"', '""', "\n", "\r", "\r\n", " ", "a", "ş", ""]


def load_corpus() -> dict:
    return json.loads(CORPUS_PATH.read_text(encoding="utf-8"))


def kept_seeds() -> list[dict]:
    return [seed for seed in load_corpus()["seeds"] if seed["decision"] == "kept"]


def kept_seed_inputs() -> list[str]:
    return [seed["input"] for seed in kept_seeds()]


random_text = st.text(max_size=120)

csv_alphabet = st.lists(st.sampled_from(SPECIAL_TOKENS), max_size=40).map("".join)

seeds_only = st.sampled_from(kept_seed_inputs())


@st.composite
def _mutate(draw, base: st.SearchStrategy[str], max_mutations: int = 4) -> str:
    text = draw(base)
    for _ in range(draw(st.integers(0, max_mutations))):
        op = draw(st.sampled_from(["insert", "delete", "replace", "duplicate", "splice"]))
        pos = draw(st.integers(0, len(text)))
        if op == "insert":
            text = text[:pos] + draw(st.sampled_from(SPECIAL_TOKENS)) + text[pos:]
        elif op == "delete" and text:
            pos = min(pos, len(text) - 1)
            text = text[:pos] + text[pos + 1 :]
        elif op == "replace" and text:
            pos = min(pos, len(text) - 1)
            text = text[:pos] + draw(st.sampled_from(SPECIAL_TOKENS)) + text[pos + 1 :]
        elif op == "duplicate" and text:
            end = draw(st.integers(pos, len(text)))
            text = text[:end] + text[pos:end] + text[end:]
        elif op == "splice":
            other = draw(base)
            cut = draw(st.integers(0, len(other)))
            text = text[:pos] + other[cut:]
    return text


llm_seeded = _mutate(seeds_only)

STRATEGIES = {
    "random_text": random_text,
    "csv_alphabet": csv_alphabet,
    "seeds_only": seeds_only,
    "llm_seeded": llm_seeded,
}


@st.composite
def csv_tables(draw):
    """Non-empty tables whose cells may contain CSV-special characters."""
    cell = st.one_of(st.text(max_size=16), st.sampled_from(SPECIAL_TOKENS))
    return draw(st.lists(st.lists(cell, min_size=1, max_size=5), min_size=1, max_size=6))
