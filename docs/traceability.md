# Traceability matrix

| Req. | Equivalence partitions | Boundary values | State transitions | Decision table | Fuzz / properties |
|---|---|---|---|---|---|
| R1 cells | `test_valid_equivalence_classes[R1-*]` | `test_boundary_values[R1-*]` | T01, T05, T06, T09 | – | F2, F6, F7 |
| R2 quoting | `[R2-*]` | `[R2-*]` | T02, T12–T15 | – | F2, F3, F6, F8 |
| R3 escaped quote | `[R3-*]` | `[R3-*]` | T11, infeasible pair | – | F3, F6 |
| R4 record separators | `[R4-*]` | `[R4-*]` | T03, T08, T18 | – | F2 |
| R5 data is unchanged | `[R5-*]` | – | – | – | seeds (Unicode, NUL, VT, U+2028) |
| R6 empty / blank / final | `[R6-*]` | `[R6-*]` | T05, T10, T20 | – | F4, F2 |
| R7 errors + location | `test_invalid_equivalence_classes_raise` | `test_error_location_boundaries` | T07, T16, T19 | D7 | F1, F2, F5, F8, F9 |
| R8 type check | `test_R8_non_string_input_is_rejected_at_api_boundary` | – | – | – | F1 |
| R9 CLI | – | – | – | D1–D9 (`tests/test_cli.py`), `tests/test_cli_inprocess.py` | – |

AI seed corpus checks (`tests/test_seed_corpus.py`) trace to the review
decisions in `ai/seed_corpus.json`, each of which names its rule (R1–R7).
