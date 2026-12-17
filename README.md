# CSV Guard: a strict CSV parser with an LLM-seeded fuzzing test suite

[![tests](https://github.com/sidarurey/csv-parser-fuzzing/actions/workflows/tests.yml/badge.svg)](https://github.com/sidarurey/csv-parser-fuzzing/actions/workflows/tests.yml)

- Application under test: `csvguard`, a small strict CSV parser (state machine) and its command-line tool.
- 148 automated tests at three levels: unit, integration (CLI subprocess), and property/fuzz.
- Four test design techniques: equivalence partitioning, boundary values, state transition, decision table.
- AI element validated with seed review and two mutation analyses: 20 hand-written mutants × 4 input strategies, and 245 mutmut mutants.

## Install and run (under 5 minutes)

Requires Python 3.10 or newer.

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
python -m pip install -r requirements.txt
pytest
```

Expected result: `148 passed` in about 2 seconds. Useful variants:

```bash
pytest -m unit                      # 122 unit tests (EP, BVA, state transitions, seed corpus)
pytest -m integration               # 17 CLI tests
pytest -m fuzz                      # 9 Hypothesis properties, 300 examples each
pytest --cov --cov-report=term      # branch coverage (parser 100 %)
HYPOTHESIS_PROFILE=thorough pytest -m fuzz   # 5,000 examples per property (~15 s)
```

## Reproduce the AI evaluation

```bash
python ai/review_seeds.py          # LLM expectation vs rules vs stdlib csv, per seed
python tools/evaluate.py           # mutation analysis, writes docs/evaluation_results.md (~25 s, deterministic)
python tools/differential_campaign.py   # 30,000 inputs vs stdlib csv (~10 s)
pip install -r requirements-dev.txt && python tools/run_mutmut.py   # 245 mutmut mutants x 3 test selections (~4 min)
```

Rebuild the report (optional; needs `pip install -r report/requirements.txt`
and LibreOffice or Word for the PDF):

```bash
python report/make_chart.py && python report/build_report.py
soffice --headless --convert-to pdf --outdir report report/CMPE411_Report_SidarUrey.docx
```

## Use the parser

```bash
python -m csvguard examples/contacts.csv
printf 'name,note\nAda,"likes, tea"\n' | python -m csvguard --compact
```

```python
from csvguard import parse_csv, CSVParseError
parse_csv('a,"b,c"\n')   # [['a', 'b,c']]
```

Malformed CSV, invalid UTF-8 or a missing file print `csvguard: <reason>` on
standard error and exit with status 2. A leading UTF-8 byte-order mark is
removed for both files and standard input.

## Parser contract (short form, full list in `docs/requirements.md`)

- R1 commas separate cells · R2 double quotes wrap a cell · R3 `""` inside quotes is one quote
- R4 LF, CRLF and CR end a record · R5 everything else is data (no trimming, no types, no header)
- R6 empty input → no rows; blank line → one empty cell; final separator adds nothing
- R7 malformed quoting → `CSVParseError` with line and column · R8 only `str` input · R9 CLI behaviour

## Project structure

```text
csvguard/          parser.py (state machine), __main__.py (CLI)
tests/             test_parser.py            unit: equivalence partitions + boundary values
                   test_state_transitions.py unit: all 19 feasible transitions + 1 infeasible
                   test_seed_corpus.py       unit: reviewed LLM seeds (kept and rejected)
                   test_cli.py               integration: decision table D1-D9, real subprocess
                   test_cli_inprocess.py     integration: same CLI in-process, for coverage
                   test_fuzz.py              fuzz: 9 Hypothesis properties with LLM-seeded inputs
fuzzing/           strategies.py (random, CSV alphabet, seeds, LLM-seeded mutation), oracles.py
ai/                seed_prompt.md (prompts, models), seed_corpus.json (41 seeds + decisions),
                   review_seeds.py, review_report.md
tools/             evaluate.py (hand-written mutants), run_mutmut.py (mutmut), differential_campaign.py
docs/              requirements, test design, traceability, evaluation and raw results
report/            course report (DOCX and PDF)
.github/workflows/ CI: tests on Python 3.10-3.14 and ruff lint on every push
```

## Results in one table

| Measure | Value |
|---|---|
| Tests (unit / integration / fuzz) | 122 / 17 / 9 = 148, all passing |
| Branch coverage | parser.py 100 %, CLI 94 % (only the `__main__` guard is unmeasured) |
| LLM seed candidates | 41 (38 kept, 3 rejected: wrong expectations) |
| Hand-written mutants killed: unit tests / random fuzz / CSV-alphabet fuzz / LLM-seeded fuzz | 19 / 6 / 17 / 17 of 20 |
| mutmut score: unit / fuzz / whole suite (245 mutants) | 91.4 % / 82.0 % / 94.3 % (all 14 survivors are equivalent) |
| Defects found and fixed | 2 in the CLI (stdin BOM kept; invalid UTF-8 on stdin silently replaced) |

See `docs/evaluation.md` for where the AI helped and where it did not.

## AI tools used

Declared in the report, section 9: Codex assistant (seed round 1) and Claude
Opus 5.5 in Claude Code (seed round 2, test and tool code review and
restructuring, documentation drafting). All AI output was reviewed; the
validation method is described in `docs/evaluation.md`.

## Background

CMPE 411 (AI-Driven Software Testing and Quality Assurance), İstanbul Bilgi
University, Fall 2026. Topic 44: *A CSV or JSON parser (yours or open
source)*. AI element: **H, fuzzing with Hypothesis seeded by LLM-generated
inputs**.
