# CSV Guard: CSV Parser Testing Project

This CMPE 411 project implements a small strict CSV parser and evaluates its
behavior with unit, command-line integration, and Hypothesis property tests.
The assigned topic is 44: “A CSV or JSON parser (yours or open source),” with
LLM-seeded fuzzing as the AI element.

## Requirements

- Python 3.10 or newer
- `pytest` and `hypothesis` (listed in `requirements.txt`)

## Install and run

From this folder, install the two test dependencies and run the complete suite:

```bash
python -m pip install -r requirements.txt
python -m pytest -q
```

The command runs unit tests for the parser, CLI integration tests, and two
Hypothesis properties. The Hypothesis tests use deterministic settings and a
reviewed set of LLM-generated examples; one property also compares generated
round trips with Python's standard `csv` module.

## Use the parser

Read a file and print parsed rows as JSON:

```bash
python -m csvguard examples/contacts.csv
```

Or read from standard input:

```bash
printf 'name,note\\nAda,"likes, tea"\\n' | python -m csvguard --compact
```

Malformed quoting returns exit status 2 and a line/column message on standard
error. UTF-8 files with a leading byte-order mark are accepted by the CLI.

## Parser contract

- Commas separate cells. Double quotes may wrap a cell; doubled quotes inside
  a quoted cell decode to one quote.
- LF, CRLF, and CR separate records outside quoted cells. Newlines inside a
  quoted cell are preserved.
- Whitespace is data and is not trimmed. Header detection and type conversion
  are outside scope.
- Empty input produces no records. A blank physical line produces one empty
  cell. A final record separator does not add another record.
- Quotes inside unquoted cells, unterminated quoted cells, and non-separator
  characters after a closing quote raise `CSVParseError`.

## Test design and AI evidence

`tests/test_parser.py` applies equivalence partitioning to empty, unquoted,
quoted, and malformed input, and boundary-value analysis to empty cells,
adjacent delimiters, record endings, and quote boundaries. `tests/test_cli.py`
checks file, stdin, and error behavior at the integration level.

The prompt and reviewed seed decisions are in `ai/seed_prompt.md` and
`ai/seed_corpus.json`. The seed corpus contains 11 kept inputs and 2 rejected
expectations. The property suite draws from the kept seeds as well as arbitrary
Unicode text, and generates tables to round-trip against the standard library.
The report records the actual test run and the limitations of this approach.

## Project files

```text
csvguard/                 parser and CLI
tests/                    unit, property, and integration tests
ai/                       generation prompt and reviewed seed corpus
examples/                 sample CSV input
```

The course report is provided separately with the submission package.

This project is for testing education. It does not attempt to cover every CSV
variant, resource limit, or spreadsheet-specific convention.
