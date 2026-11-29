# Requirements under test

These are the written rules for `csvguard`. Every test names the rule it
checks (see `traceability.md`).

| ID | Requirement |
|---|---|
| R1 | A comma separates cells. `n` commas in a record give `n + 1` cells; empty cells are kept. Records may have different lengths. |
| R2 | A cell may be wrapped in double quotes (U+0022). Inside a quoted cell, commas, LF, CR and CRLF are data and are preserved exactly. |
| R3 | Inside a quoted cell, two double quotes decode to one double quote. |
| R4 | Outside quotes, LF, CRLF and CR each end one record. No other character (for example U+2028 or vertical tab) ends a record. |
| R5 | Every other character is data: whitespace is not trimmed, Unicode is not normalized, values are not converted (no header detection, no types). |
| R6 | Empty input gives no records. A blank physical line gives one record with one empty cell. A final record separator does not add an extra record. |
| R7 | Malformed quoting raises `CSVParseError` (a `ValueError`) with a one-based `line` and `column`: a quote inside an unquoted cell, an unterminated quoted cell, or any character other than comma or record separator after a closing quote. |
| R8 | `parse_csv` accepts only `str`; any other type raises `TypeError`. |
| R9 | CLI `python -m csvguard [file] [--compact]`: reads a file or standard input as strict UTF-8 and removes one leading byte-order mark in both cases; prints the rows as UTF-8 JSON (indented, or one line with `--compact`); on malformed CSV, invalid UTF-8 or an unreadable file it prints `csvguard: <reason>` to standard error, nothing to standard output, and exits with status 2. |

Out of scope: other delimiters, header handling, type conversion, streaming
of very large files, resource limits, spreadsheet conventions (formula
injection, Excel `sep=` lines).
