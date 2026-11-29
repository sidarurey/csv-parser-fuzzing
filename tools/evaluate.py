"""Validate the AI element with mutation analysis.

Question: do LLM-seeded fuzz inputs find more injected defects, and find them
faster, than fuzzing without the LLM seeds?

Method
------
1. MUTANTS below are 20 small, hand-written faults in csvguard/parser.py
   (one textual change each). Each one models a plausible programming error.
2. For every mutant and every input strategy (fuzzing/strategies.py) a
   Hypothesis campaign of BUDGET examples runs the oracles in
   fuzzing/oracles.py against the mutated parser. A mutant is *killed* when
   any oracle fails. Each campaign is repeated with RUNS different random
   seeds; we report the kill rate and the median number of examples needed
   until the first failing input.
3. The unit + state-transition tests (no AI) are run once against every
   mutant as a reference point.

Run:  python tools/evaluate.py            (about 1-2 minutes)
      python tools/evaluate.py --quick    (fewer runs, for a smoke check)
Results are written to docs/evaluation_results.md and docs/evaluation_results.json.
"""

from __future__ import annotations

import json
import random
import shutil
import statistics
import subprocess
import sys
import tempfile
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from hypothesis import HealthCheck, given, seed, settings  # noqa: E402

from csvguard import parser as real_parser  # noqa: E402
from fuzzing import oracles  # noqa: E402
from fuzzing.strategies import STRATEGIES  # noqa: E402

PARSER_SOURCE = (ROOT / "csvguard" / "parser.py").read_text(encoding="utf-8")

# (id, description, old text, new text, occurrence index of old text)
MUTANTS = [
    ("M01", "START: comma adds ' ' instead of an empty cell", 'row.append("")', 'row.append(" ")', 0),
    ("M02", "newline_width: CRLF counted as one char", "return 2", "return 1", 0),
    ("M03", "newline_width: CR followed by CR treated as CRLF", 'text[index + 1] == "\\n"', 'text[index + 1] == "\\r"', 0),
    ("M04", "UNQUOTED: quote accepted as data",
     'raise CSVParseError("quote inside an unquoted field", line, column)',
     "field.append(char); i += 1; column += 1", 0),
    ("M05", "QUOTED: escaped quote decodes to two quotes", "field.append('\"')", "field.append('\"\"')", 0),
    ("M06", "QUOTED: escaped quote skips only one char", "i += 2\n                    column += 2", "i += 1\n                    column += 2", 0),
    ("M07", "QUOTED: CRLF inside quotes loses the LF", 'field.append("\\n")', "pass", 0),
    ("M08", "QUOTED: CRLF inside quotes not counted as a line", "line += 1\n                    column = 1", "line += 0\n                    column = 1", 0),
    ("M09", "AFTER_QUOTE: text after closing quote accepted",
     'raise CSVParseError(\n                    "unexpected character after a closing quote", line, column\n                )',
     "field.append(char); i += 1; column += 1", 0),
    ("M10", "EOF: empty unterminated quote accepted", "if state == QUOTED:\n        raise", "if state == QUOTED and field:\n        raise", 0),
    ("M11", "EOF: final record kept only if row/field non-empty",
     "if record_started or row or field or state in (UNQUOTED, AFTER_QUOTE):", "if row or field:", 0),
    ("M12", "empty input returns one empty row", 'if text == "":\n        return []', 'if text == "":\n        return [[""]]', 0),
    ("M13", "START: comma advances column by 2", "i += 1\n                column += 1", "i += 1\n                column += 2", 0),
    ("M14", "UNQUOTED: comma does not clear the field", 'row.append("".join(field))\n                field = []', 'row.append("".join(field))', 0),
    ("M15", "AFTER_QUOTE: comma does not clear the field", 'row.append("".join(field))\n                field = []', 'row.append("".join(field))', 1),
    ("M16", "QUOTED: quote+comma treated as an escape", "text[i + 1] == '\"'", "text[i + 1] in '\",'", 0),
    ("M17", "START: CR at cell start is data", 'elif char in "\\r\\n":\n                finish_record()', 'elif char == "\\n":\n                finish_record()', 0),
    ("M18", "UNQUOTED: CR is data", 'elif char in "\\r\\n":\n                finish_record()', 'elif char == "\\n":\n                finish_record()', 1),
    ("M19", "finish_record does not reset the state", "        state = START\n        record_started = False", "        record_started = False", 0),
    ("M20", "START+other: record_started not set (likely equivalent)",
     "field.append(char)\n                state = UNQUOTED\n                record_started = True",
     "field.append(char)\n                state = UNQUOTED", 0),
]

BUDGET = 300          # examples per campaign, same as the suite's default profile
RUNS = 5              # independent random seeds per (mutant, strategy)


def mutate(source: str, old: str, new: str, occurrence: int) -> str:
    start = -1
    for _ in range(occurrence + 1):
        start = source.find(old, start + 1)
        if start < 0:
            raise ValueError(f"mutation anchor not found: {old!r}")
    return source[:start] + new + source[start + len(old) :]


def load_parse(source: str):
    module = types.ModuleType("mutant_parser")
    exec(compile(source, "mutant_parser.py", "exec"), module.__dict__)
    # The oracles catch the real CSVParseError class; reuse it in the mutant.
    module.CSVParseError = real_parser.CSVParseError
    module.parse_csv.__globals__["CSVParseError"] = real_parser.CSVParseError
    return module.parse_csv


def campaign(parse, strategy, run_seed: int, budget: int):
    """Return the 1-based index of the first failing example, or None."""
    counter = {"n": 0, "first": None}

    @seed(run_seed)
    @settings(max_examples=budget, database=None, deadline=None, derandomize=False,
              suppress_health_check=list(HealthCheck), phases=["generate"])
    @given(strategy)
    def check(text):
        counter["n"] += 1
        try:
            oracles.check_all(parse, text)
        except Exception:
            if counter["first"] is None:
                counter["first"] = counter["n"]
            raise

    try:
        check()
    except Exception:
        pass
    return counter["first"]


def unit_suite_kills(source: str) -> bool:
    """Run the hand-written (non-AI) unit and state-transition tests on a mutant."""
    with tempfile.TemporaryDirectory() as tmp:
        copy = Path(tmp) / "repo"
        shutil.copytree(ROOT, copy, ignore=shutil.ignore_patterns(".git", ".venv", "__pycache__", ".pytest_cache", ".hypothesis"))
        (copy / "csvguard" / "parser.py").write_text(source, encoding="utf-8")
        result = subprocess.run(
            [sys.executable, "-m", "pytest", "-q", "-x", "-p", "no:cacheprovider", "-p", "no:cov",
             "tests/test_parser.py", "tests/test_state_transitions.py"],
            cwd=copy, capture_output=True, text=True,
        )
        return result.returncode != 0


def main() -> int:
    quick = "--quick" in sys.argv
    runs = 2 if quick else RUNS
    rng = random.Random(411)
    run_seeds = [rng.randrange(2**32) for _ in range(runs)]

    # Sanity check: the unmutated parser must pass every oracle.
    original = load_parse(PARSER_SOURCE)
    for name, strategy in STRATEGIES.items():
        assert campaign(original, strategy, run_seeds[0], BUDGET) is None, f"oracle fails on original with {name}"

    results = []
    for mid, desc, old, new, occ in MUTANTS:
        source = mutate(PARSER_SOURCE, old, new, occ)
        parse = load_parse(source)
        row = {"id": mid, "description": desc, "unit_tests_kill": unit_suite_kills(source), "strategies": {}}
        for name, strategy in STRATEGIES.items():
            firsts = [campaign(parse, strategy, s, BUDGET) for s in run_seeds]
            hits = [f for f in firsts if f is not None]
            row["strategies"][name] = {
                "kills": len(hits),
                "runs": runs,
                "median_examples_to_kill": statistics.median(hits) if hits else None,
            }
        results.append(row)
        print(mid, "unit:", row["unit_tests_kill"],
              {k: f"{v['kills']}/{v['runs']}" for k, v in row["strategies"].items()}, flush=True)

    write_reports(results, runs)
    return 0


def write_reports(results, runs):
    names = list(STRATEGIES)
    (ROOT / "docs").mkdir(exist_ok=True)
    (ROOT / "docs" / "evaluation_results.json").write_text(
        json.dumps({"budget": BUDGET, "runs": runs, "mutants": results}, indent=2) + "\n", encoding="utf-8")

    lines = [
        "# Evaluation results (generated by `python tools/evaluate.py`)",
        "",
        f"Budget: {BUDGET} Hypothesis examples per campaign, {runs} campaigns (random seeds) per mutant and strategy.",
        "Cell format: campaigns that killed the mutant / campaigns run (median examples until the first failing input).",
        "",
        "| Mutant | Fault | Unit+state tests | " + " | ".join(names) + " |",
        "|---|---|---|" + "---|" * len(names),
    ]
    for r in results:
        cells = []
        for n in names:
            s = r["strategies"][n]
            med = s["median_examples_to_kill"]
            cells.append(f"{s['kills']}/{s['runs']}" + (f" ({med:g})" if med is not None else ""))
        lines.append(f"| {r['id']} | {r['description']} | {'killed' if r['unit_tests_kill'] else 'survived'} | " + " | ".join(cells) + " |")

    lines += ["", "## Summary", "", "| Strategy | Mutants killed in at least one campaign | Mutants killed in every campaign | Kill rate over all campaigns |", "|---|---|---|---|"]
    unit = sum(r["unit_tests_kill"] for r in results)
    lines.append(f"| unit + state-transition tests (no AI) | {unit}/{len(results)} | {unit}/{len(results)} | - |")
    for n in names:
        any_kill = sum(r["strategies"][n]["kills"] > 0 for r in results)
        all_kill = sum(r["strategies"][n]["kills"] == runs for r in results)
        total = sum(r["strategies"][n]["kills"] for r in results)
        lines.append(f"| {n} | {any_kill}/{len(results)} | {all_kill}/{len(results)} | {100 * total / (runs * len(results)):.0f}% |")
    (ROOT / "docs" / "evaluation_results.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    raise SystemExit(main())
