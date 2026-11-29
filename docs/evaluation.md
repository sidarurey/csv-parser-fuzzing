# Critical evaluation of the AI element

AI element (brief option H, topic 44): Hypothesis fuzzing seeded by
LLM-generated CSV inputs. This page collects the evidence; the numbers come
from `python ai/review_seeds.py` and `python tools/evaluate.py`.

## 1. Was the LLM output correct? (seed review)

| Round | Model | Candidates | Wrong expectations | Kept | Rejected |
|---|---|---|---|---|---|
| 1 | Codex assistant | 13 | 2 (15 %) | 11 | 2 |
| 2 | Claude Opus 5.5 | 28 | 1 (4 %) | 27 | 1 |
| **Total** | | **41** | **3 (7 %)** | **38** | **3** |

The three wrong expectations, all caught by `ai/review_seeds.py` before use:

1. `a"b,c` → LLM expected `[['a"b', 'c']]`. That is how Python's `csv`
   module and most spreadsheets behave, but rule R7 rejects it. The LLM
   reproduced the "popular" behaviour instead of the written rule.
2. `"value" tail,next` → LLM expected the text after the closing quote to be
   merged into the cell (`value tail`). R7 rejects it.
3. `﻿a,b` → LLM expected the parser to strip the byte-order mark. The
   rules treat it as data at the API level (R5); only the CLI strips it (R9).
   Keeping this seed would have moved BOM handling into the wrong layer.

All three are the same kind of error: the model filled a gap with a
convention from other CSV tools instead of the rule it was given. A seed
whose expectation is wrong would have become an *incorrect oracle* in
`test_seed_corpus.py`, so human review of the expectations is essential.

Disagreement with stdlib `csv` was **not** used as a reason to reject: 2 kept
round-2 seeds disagree with `csv` because of the two documented deviations.

## 2. Did the LLM seeds make the fuzzer better? (mutation analysis)

20 hand-written mutants of `csvguard/parser.py`; 300 examples per campaign;
5 campaigns with different random seeds per mutant and strategy.

| Input strategy | Uses AI? | Mutants killed (any campaign) | Killed in every campaign | Kill rate over 100 campaigns |
|---|---|---|---|---|
| `random_text` (Hypothesis `st.text`) | no | 6/20 | 5/20 | 26 % |
| `csv_alphabet` (hand-picked CSV characters) | no | 17/20 | 15/20 | 80 % |
| `seeds_only` (LLM seeds, unmutated) | yes | 15/20 | 15/20 | 75 % |
| **`llm_seeded`** (LLM seeds + mutation) | **yes** | **17/20** | **16/20** | **83 %** |
| unit + state-transition tests | no | 19/20 | – | – |

Full per-mutant table: `evaluation_results.md` (iteration 2) and
`evaluation_results_v1_before_fixes.md` (iteration 1).

**Where the AI helped.**
- Against the realistic baseline of plain random text the LLM-seeded fuzzer
  kills 3x as many mutants (83 % vs 26 % kill rate). Random Unicode text
  almost never contains a quote followed by a comma or a CRLF, so it cannot
  reach most of the state machine.
- On mutants that need a *structured* input, seeds are found very quickly:
  M14 and M19 in a median of 1 example, M15 in 9 (csv_alphabet: 108 and only
  3 of 5 campaigns).

**Where the AI did not help, or misled.**
- A hand-written CSV alphabet *without any AI* is almost as strong (80 % vs
  83 %; 17 vs 17 mutants). Most of the gain comes from domain knowledge
  ("use quotes, commas, CR, LF"), which a tester can write down in one line.
  The LLM adds only a small, consistent edge (M13, M15).
- Seeds without mutation miss M13 completely and found M02/M03 only after the
  oracle was improved: the LLM wrote "nice" inputs, not hostile ones.
- Mutation makes some kills *slower* than the plain seeds (M11: median 47
  examples vs 15), because many mutated inputs become malformed and are
  rejected early.

## 2b. Tool-generated mutants (mutmut)

The 20 hand-written mutants might be biased towards faults I already had in
mind, so mutmut generated every mutant it could for `parser.py` (245) and ran
them against three test selections (`python tools/run_mutmut.py`,
`mutmut_results.md`).

| Test selection | Detected (killed + timeout) | Mutation score |
|---|---|---|
| unit tests only (no AI) | 224 / 245 | 91.4 % |
| fuzz tests only (LLM-seeded + random) | 201 / 245 | 82.0 % |
| whole suite | 231 / 245 | **94.3 %** |

All 14 survivors of the whole suite are **equivalent mutants** (checked by hand):
9 change `record_started`, 3 change the boolean condition that uses it (the
variable is redundant: whenever it matters, `field`, `row` or the state already
decide), 1 sets `state = None` after a closing quote (the `else` branch then
behaves exactly like AFTER_QUOTE), and 1 changes `text == ""` (empty input
also yields `[]` without the shortcut). So every non-equivalent mutant
(231/231) is detected.

The overlap shows what fuzzing adds: 194 mutants are detected by both, 30
only by the unit tests, **7 only by the fuzz tests**, 14 by neither. The fuzz
suite alone is clearly weaker than the hand-designed unit tests (82 % vs
91 %), but it is not redundant.

Before I strengthened the tests, the first mutmut run left 26 survivors. 12 of
them were real gaps, not equivalent mutants:

- 4 changed an error message (`"XXquote inside an unquoted fieldXX"`). They
  survived because `pytest.raises(match=...)` does a regex *search*. The tests
  now compare the whole message.
- 2 turned the letter `X` into a record separator inside quotes or after a
  closing quote (`"\r\n"` → `"XX\r\nXX"`); no test used an upper-case X
  there. Added F8 (independently computed error location after any quoted
  content) and F9 (any character after a closing quote is an error), plus F7
  (plain text is one cell) for the unquoted states.
- 6 broke line or column counting in branches without a location test
  (line 3, column reset after each kind of separator, column after a comma
  that follows a closing quote). Added 8 boundary cases.

## 3. Weaknesses found in my own validation

The mutation run did not only rate the AI; it also showed weaknesses in my
oracle and in my hand-written tests:

| Finding | Evidence | Action |
|---|---|---|
| Oracle blind spot: the differential oracle dropped every `[]`/`['']` row, so "empty input gives `[[""]]`" (M12) passed all fuzzers. | iteration 1: M12 0/5 for every strategy | Oracle now compares row counts (`_same_rows`). Iteration 2: M12 killed 5/5 by three strategies. |
| Unit-test gap: a wrong column after a leading comma (M13) survived all hand-written tests; only fuzzers caught it (via the location oracle). | iteration 1: unit tests "survived" | Two boundary cases added (`R7-column-after-leading-comma`, `R7-column-after-empty-cell`). |
| M04 (quote inside unquoted cell accepted) is invisible to every fuzzer because the reference oracle (stdlib `csv`) is lenient in exactly this case. | 0/5 in both iterations | Not fixable with this oracle; covered by unit tests T07 and EP class. Documented limitation. |
| M08 (wrong line number after a quoted CRLF) is invisible to fuzzers: the location oracle only checks bounds. | 0/5 | Covered by boundary test `R7-line-count-after-quoted-CRLF`. |
| The reference oracle depends on the Python version: on 3.10 (first CI run) `csv.reader` rejects NUL and `csv.writer` leaves a lone CR unquoted, so F2, F3 and F6 failed although csvguard was right. | CI run on 3.10: 3 failed, 134 passed | Round trip now uses a version-independent writer (`oracles.to_csv`); the NUL difference is documented deviation 3. One random-text kill (M10) disappeared, because it came from the stdlib writer quirk, not from csvguard. |
| M20 survives everything. | 0/5 + unit | Equivalent mutant: `record_started` is redundant when the cell is non-empty (field or state already trigger the final record). |

## 4. What I would not trust the AI to do without a human

- **Decide expected results.** 3 of 41 expectations were wrong, and all three
  looked plausible because they match other CSV tools.
- **Decide whether fuzzing is good enough.** A green fuzz run said nothing
  about M04, M08 and M12; only mutation analysis showed it. The quality of a
  fuzzer is limited by its oracle, not by how clever its inputs are.

## 5. Threats to validity

- The 20 strategy-comparison mutants were written by hand. The 245 mutmut
  mutants remove that bias for the *suite* score, but the comparison of input
  strategies (section 2) still uses only the 20 hand-written ones.
- Round 2 seeds were generated by a model that could see the parser source,
  so its 4 % error rate is probably optimistic (declared in `ai/seed_prompt.md`).
- 5 campaigns per cell is small; medians of 5 values are noisy. The
  qualitative ranking (random ≪ seeds-only < csv_alphabet ≈ llm_seeded) was
  stable between iteration 1 and iteration 2.
- The parser is small (113 statements); results may not transfer to large
  parsers with deeper state.
