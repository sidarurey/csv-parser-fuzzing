# Evaluation results, iteration 1 (before the oracle fix and the M13 unit test)

Budget: 300 Hypothesis examples per campaign, 5 campaigns (random seeds) per mutant and strategy.
Cell format: campaigns that killed the mutant / campaigns run (median examples until the first failing input).

| Mutant | Fault | Unit+state tests | random_text | csv_alphabet | seeds_only | llm_seeded |
|---|---|---|---|---|---|---|
| M01 | START: comma adds ' ' instead of an empty cell | killed | 5/5 (24) | 5/5 (2) | 5/5 (6) | 5/5 (7) |
| M02 | newline_width: CRLF counted as one char | killed | 0/5 | 5/5 (63) | 0/5 | 5/5 (118) |
| M03 | newline_width: CR followed by CR treated as CRLF | killed | 0/5 | 5/5 (63) | 0/5 | 5/5 (118) |
| M04 | UNQUOTED: quote accepted as data | killed | 0/5 | 0/5 | 0/5 | 0/5 |
| M05 | QUOTED: escaped quote decodes to two quotes | killed | 0/5 | 5/5 (36) | 5/5 (10) | 5/5 (31) |
| M06 | QUOTED: escaped quote skips only one char | killed | 0/5 | 5/5 (33) | 5/5 (10) | 5/5 (26) |
| M07 | QUOTED: CRLF inside quotes loses the LF | killed | 0/5 | 5/5 (79) | 5/5 (25) | 5/5 (60) |
| M08 | QUOTED: CRLF inside quotes not counted as a line | killed | 0/5 | 0/5 | 0/5 | 0/5 |
| M09 | AFTER_QUOTE: text after closing quote accepted | killed | 0/5 | 5/5 (28) | 5/5 (14) | 5/5 (12) |
| M10 | EOF: empty unterminated quote accepted | killed | 1/5 (56) | 5/5 (15) | 5/5 (24) | 5/5 (53) |
| M11 | EOF: final record kept only if row/field non-empty | killed | 0/5 | 5/5 (5) | 5/5 (15) | 5/5 (47) |
| M12 | empty input returns one empty row | killed | 0/5 | 0/5 | 0/5 | 0/5 |
| M13 | START: comma advances column by 2 | survived | 0/5 | 2/5 (65) | 0/5 | 3/5 (217) |
| M14 | UNQUOTED: comma does not clear the field | killed | 5/5 (67) | 5/5 (17) | 5/5 (1) | 5/5 (1) |
| M15 | AFTER_QUOTE: comma does not clear the field | killed | 0/5 | 3/5 (108) | 5/5 (8) | 5/5 (9) |
| M16 | QUOTED: quote+comma treated as an escape | killed | 0/5 | 5/5 (72) | 5/5 (8) | 5/5 (9) |
| M17 | START: CR at cell start is data | killed | 1/5 (124) | 5/5 (6) | 5/5 (18) | 5/5 (31) |
| M18 | UNQUOTED: CR is data | killed | 5/5 (74) | 5/5 (7) | 5/5 (12) | 5/5 (6) |
| M19 | finish_record does not reset the state | killed | 5/5 (2) | 5/5 (4) | 5/5 (1) | 5/5 (1) |
| M20 | START+other: record_started not set (likely equivalent) | survived | 0/5 | 0/5 | 0/5 | 0/5 |

## Summary

| Strategy | Mutants killed in at least one campaign | Mutants killed in every campaign | Kill rate over all campaigns |
|---|---|---|---|
| unit + state-transition tests (no AI) | 18/20 | 18/20 | - |
| random_text | 6/20 | 4/20 | 22% |
| csv_alphabet | 16/20 | 14/20 | 75% |
| seeds_only | 13/20 | 13/20 | 65% |
| llm_seeded | 16/20 | 15/20 | 78% |
