# Test design

Four techniques from the course are applied. Each table row is implemented by
one parametrized case whose pytest id starts with the requirement id.

## Table 1. Equivalence partitioning (`tests/test_parser.py`)

| Input class | Valid? | Representative | Expected | Requirement |
|---|---|---|---|---|
| empty text | valid | `""` | `[]` | R6 |
| one unquoted cell | valid | `single` | `[["single"]]` | R1 |
| several unquoted cells | valid | `a,b,c` | 3 cells | R1 |
| several records | valid | `a,b\n1,2` | 2 rows | R4 |
| quoted cell containing comma | valid | `"a,b",c` | `a,b` is one cell | R2 |
| quoted cell containing newline | valid | `"first\nsecond",end` | newline kept | R2 |
| quoted cell with escaped quote | valid | `"She said ""go"""` | `She said "go"` | R3 |
| whitespace / Unicode / numbers | valid | ` left ,right `, `şehir`, `1,2.5,true` | unchanged strings | R5 |
| ragged rows | valid | `a,b,c\n1` | 3 and 1 cells | R1 |
| quote inside unquoted cell | invalid | `a"b,c` | `CSVParseError` | R7 |
| unterminated quoted cell | invalid | `"unfinished` | `CSVParseError` | R7 |
| text after closing quote | invalid | `"a"x,b` | `CSVParseError` | R7 |
| non-`str` argument | invalid | `None`, `b"a,b"`, `42`, `["a,b"]` | `TypeError` | R8 |

## Table 2. Boundary value analysis (`tests/test_parser.py`)

| Boundary | Values on / next to the edge | Requirement |
|---|---|---|
| number of cells (0 chars between commas) | `,b` · `a,` · `,,` · `x` | R1 |
| blank line / final separator | `\n` · `one\n\ntwo` · `a,b\n1,2\n` vs `a,b\n1,2` | R6 |
| CR vs CRLF | `a\r` (CR is the last char) · `a\r\r` · `a\n\rb` · `a,b\r\n…` | R4 |
| quote count | `""` (empty) · `""""` (one quote) · `"""a"` · `"""` (unterminated) · `"` | R2, R3, R7 |
| quote position | `a"` (last char of unquoted cell) · `"a"x` (first char after closing quote) | R7 |
| error position | line 1 vs line 2; column after quoted CRLF / CR; column after a leading comma | R7 |

## Figure 1. State machine (`tests/test_state_transitions.py`)

```text
              comma (add empty cell)
             +------+
             v      |
        +---------+ |  newline (end record)
  ----> |  START  |-+------------------------+
        +---------+                          |
         |  ^  ^ quote                       |
   other |  |  +-------------+               |
         v  | comma/newline  v               |
   +----------+       +---------+  quote quote (escape)
   | UNQUOTED |       | QUOTED  |<----+
   +----------+       +---------+-----+
     |  quote -> ERROR   |  quote    EOF -> ERROR
     |                   v
     |             +-------------+  other -> ERROR
     |             | AFTER_QUOTE |  comma/newline -> START
     |             +-------------+
     +-- EOF -> done          EOF -> done
```

## Table 3. State transition table (20 state/event pairs)

| Id | From | Event | To | Test input |
|---|---|---|---|---|
| T01 | START | comma | START (empty cell) | `,x` |
| T02 | START | quote | QUOTED | `"x"` |
| T03 | START | newline | START (end record) | `\nx` |
| T04 | START | other | UNQUOTED | `x` |
| T05 | START | EOF | done | `x,` |
| T06 | UNQUOTED | comma | START | `a,b` |
| T07 | UNQUOTED | quote | **ERROR** | `a"` |
| T08 | UNQUOTED | newline | START | `a\nb` |
| T09 | UNQUOTED | other | UNQUOTED | `abc,d` |
| T10 | UNQUOTED | EOF | done | `ab` |
| T11 | QUOTED | quote + quote | QUOTED (escape) | `"a""b"` |
| T12 | QUOTED | quote | AFTER_QUOTE | `"a"` |
| T13 | QUOTED | comma | QUOTED | `"a,b"` |
| T14 | QUOTED | newline | QUOTED | `"a\nb"` |
| T15 | QUOTED | other | QUOTED | `"ab"` |
| T16 | QUOTED | EOF | **ERROR** | `"ab` |
| T17 | AFTER_QUOTE | comma | START | `"a",b` |
| T18 | AFTER_QUOTE | newline | START | `"a"\nb` |
| T19 | AFTER_QUOTE | other | **ERROR** | `"a"b` |
| T20 | AFTER_QUOTE | EOF | done | `"a"` |
| — | AFTER_QUOTE | quote | infeasible | `"a""` stays in QUOTED (escape) |

All 19 feasible transitions are covered (100 % transition coverage); the
infeasible pair is documented by `test_infeasible_transition_after_quote_then_quote`.

## Table 4. CLI decision table (`tests/test_cli.py`)

| Rule | Source | Content | BOM | `--compact` | Exit | stdout | stderr |
|---|---|---|---|---|---|---|---|
| D1 | file | valid UTF-8 | no | no | 0 | JSON rows | empty |
| D2 | file | valid UTF-8 | yes | no | 0 | same rows (BOM removed) | empty |
| D3 | stdin | valid UTF-8 | no | no | 0 | JSON rows | empty |
| D4 | stdin | valid UTF-8 | yes | no | 0 | same rows (BOM removed) | empty |
| D5 | stdin | valid | – | yes / no | 0 | one line / indented | empty |
| D6 | stdin | non-ASCII, `LC_ALL=C` | – | yes | 0 | UTF-8 JSON | empty |
| D7 | file / stdin | malformed CSV | – | – | 2 | empty | message with line and column |
| D8 | file / stdin | invalid UTF-8 | – | – | 2 | empty | `csvguard: … utf-8 …` |
| D9 | file (missing) | – | – | – | 2 | empty | `No such file` |

Rules D4 and D8 (stdin) **failed on the original CLI**: it kept the BOM
(`"﻿a"`) and silently replaced invalid bytes with U+FFFD. Both defects
were fixed in `csvguard/__main__.py` (see the report, section 7).

## Properties and fuzzing (`tests/test_fuzz.py`)

| Id | Oracle | Requirement |
|---|---|---|
| F1 | only `CSVParseError`; rows are non-empty lists of `str` | R7, R8 |
| F2 | differential: same result as `csv.reader(strict=True)` except the documented deviations (3 on Python 3.10) | R1–R4, R7 |
| F3 | round trip: `csv.writer` output of the rows parses to the same rows | R2, R3 |
| F4 | metamorphic: appending one LF to accepted input changes nothing | R6 |
| F5 | error location is inside the input | R7 |
| F6 | any generated table survives write → parse | R1–R3 |
| F7 | text without comma, quote, CR, LF is exactly one cell | R1, R4, R5 |
| F8 | error line/column for `"<content>"x`, computed independently from the input | R2, R7 |
| F9 | any character other than comma / separator after a closing quote is an error at column 4 | R7 |

F7–F9 were added after the mutmut run showed surviving mutants (see `evaluation.md`, section 3).
