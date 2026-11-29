# Prompts used to draft fuzzing seeds

The AI element of this project (brief option H, topic 44) is **Hypothesis
fuzzing seeded by LLM-generated inputs**. An LLM drafts concrete CSV inputs
with expected results; every draft is checked by `ai/review_seeds.py` and a
human decision (kept / rejected) is recorded in `ai/seed_corpus.json`. Kept
seeds become (a) exact Hypothesis `@example`s and (b) the starting points that
the `llm_seeded` strategy in `fuzzing/strategies.py` mutates.

## Round 1 (23 November 2026)

Model: Codex assistant (model build not exposed in that interface).
Result: 13 candidates, 11 kept, 2 rejected (wrong expectations).

```text
You are helping test a small strict CSV parser for CMPE 411 topic 44. The
parser accepts comma separators, double-quoted fields, doubled quotes inside
quoted fields, and LF, CRLF, or CR record separators. It preserves whitespace
and newlines inside quoted fields. It rejects a quote inside an unquoted field,
an unterminated quoted field, and any non-separator character after a closing
quote. Empty input means no rows; a blank line means one empty cell; a final
record separator adds no extra row.

Suggest a compact, varied set of concrete CSV input strings with expected
results or expected parse errors. Include quoted commas, escaped quotes,
embedded line breaks, empty cells, Unicode, record-separator boundaries, and
malformed quoting. Do not assume a header, trim whitespace, or invent type
conversion. Mark any ambiguous case instead of guessing.
```

## Round 2 (29 November 2026)

Model: Claude Opus 5.5 (`claude-opus-5-5`) in Claude Code, default settings.
Result: 28 candidates, 27 kept, 1 rejected (wrong expectation).

Round 1 seeds were mostly "textbook" cases. Round 2 asked for inputs that a
careless implementation gets wrong, to give the mutation-based fuzzer more
diverse starting points:

```text
Same parser rules as before (paste of the round 1 rule paragraph).

The first seed set covers the textbook cases. Now suggest 25-30 additional
inputs that a careless CSV implementation would get wrong: characters that
look like separators or quotes but are not (Unicode line separators, vertical
tab, typographic quotes, semicolons), invisible characters (NUL, BOM,
combining accents, emoji modifiers), quote placement one character before or
after a legal position, CR versus CRLF at the end of input, and long runs of
separators. Give each input as a JSON string with either the expected rows or
the expected error message. Do not assume a header or trimming. Mark any case
where the rules do not decide the answer.
```

The round 2 list was produced directly in the coding session (no separate
API call), with the instruction above as the task. The raw candidates and the
model's expectations are preserved unchanged in `seed_corpus.json`
(`expected` / `expected_error` fields, `round: 2`).

**Threat to validity (declared):** the round 2 model was used inside the
same coding session in which the parser source was visible, so its
expectations were not produced "blind" from the rules alone. This probably
explains why it made fewer wrong predictions (1/28) than round 1 (2/13). The
review oracle (written rules + stdlib `csv`) does not depend on the model, so
the kept seeds are still validated; only the error rate of the model is
probably optimistic.

## Review procedure (both rounds)

1. `python ai/review_seeds.py` compares the LLM expectation with the parser
   (which implements the written rules R1-R8) and with Python's `csv` module.
2. A human reads every row. A seed whose expectation contradicts a written rule
   is **rejected** and the reason is written in the `review` field; the correct
   answer is stored next to it (`correct_error` / `correct_expected`).
3. Disagreement with stdlib `csv` alone is *not* a reason to reject: the two
   documented deviations (blank line, quote inside an unquoted cell) are
   checked against the rules instead.
4. `python ai/review_seeds.py --write` saves the table to `ai/review_report.md`.
