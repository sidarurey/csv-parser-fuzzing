"""Build the course report (report/CMPE411_Report_SidarUrey.docx) from the
official template, so headings, fonts, table style, header and footer are the
template's own. Numbers come from docs/evaluation_results*.json and
ai/seed_corpus.json, so the report cannot drift from the repository.

Run:  python report/make_chart.py && python report/build_report.py
Needs: python-docx, matplotlib (report/requirements.txt). The template file
must be at report/Project_Report_Template.docx.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = ROOT / "report" / "Project_Report_Template.docx"
OUT = ROOT / "report" / "CMPE411_Report_SidarUrey.docx"
FIG = ROOT / "report" / "figures"

NAVY, ORANGE, GREY = "14213D", "B34A18", "555555"
MONO = "Courier New"

ev2 = json.loads((ROOT / "docs" / "evaluation_results.json").read_text(encoding="utf-8"))
ev1 = json.loads((ROOT / "docs" / "evaluation_results_v1_before_fixes.json").read_text(encoding="utf-8"))
seeds = json.loads((ROOT / "ai" / "seed_corpus.json").read_text(encoding="utf-8"))["seeds"]

doc = Document(TEMPLATE)
body = doc.element.body
for child in list(body):
    if child.tag != qn("w:sectPr"):
        body.remove(child)

_fig = 0
_tab = 0


# ----------------------------------------------------------------- helpers
def add_runs(paragraph, text, size=None, color=None, bold=False):
    """Inline markup: **bold**, `code`, *italic*."""
    for part in re.split(r"(\*\*[^*]+\*\*|`[^`]+`|\*[^*]+\*)", text):
        if not part:
            continue
        if part.startswith("**"):
            run = paragraph.add_run(part[2:-2]); run.bold = True
        elif part.startswith("`"):
            run = paragraph.add_run(part[1:-1]); run.font.name = MONO
            run._element.rPr.rFonts.set(qn("w:hAnsi"), MONO)
            run.font.size = Pt(9.5)
        elif part.startswith("*"):
            run = paragraph.add_run(part[1:-1]); run.italic = True
        else:
            run = paragraph.add_run(part)
        if bold:
            run.bold = True
        if size and not part.startswith("`"):
            run.font.size = Pt(size)
        if color:
            run.font.color.rgb = RGBColor.from_string(color)
    return paragraph


def spacing(paragraph, before=0, after=120):
    pf = paragraph.paragraph_format
    pf.space_before, pf.space_after = Pt(before / 20), Pt(after / 20)


def para(text, after=120, align=None):
    p = doc.add_paragraph()
    add_runs(p, text)
    spacing(p, after=after)
    if align:
        p.alignment = align
    return p


def h2(text):
    p = doc.add_paragraph(style="Heading2")
    p.add_run(text)
    p.paragraph_format.keep_with_next = True
    return p


def h3(text):
    p = doc.add_paragraph()
    add_runs(p, text, bold=True, color=NAVY)
    spacing(p, before=120, after=60)
    p.paragraph_format.keep_with_next = True
    return p


def bullet(text):
    p = doc.add_paragraph(style="ListParagraph")
    pPr = p._p.get_or_add_pPr()
    numPr = OxmlElement("w:numPr")
    ilvl = OxmlElement("w:ilvl"); ilvl.set(qn("w:val"), "0")
    num = OxmlElement("w:numId"); num.set(qn("w:val"), "2")
    numPr.append(ilvl); numPr.append(num); pPr.append(numPr)
    add_runs(p, text)
    spacing(p, after=60)
    return p


def code(text):
    for i, line in enumerate(text.strip("\n").split("\n")):
        p = doc.add_paragraph()
        run = p.add_run(line if line else " ")
        run.font.name = MONO; run._element.rPr.rFonts.set(qn("w:hAnsi"), MONO)
        run.font.size = Pt(8.5)
        shd = OxmlElement("w:shd"); shd.set(qn("w:val"), "clear"); shd.set(qn("w:fill"), "EEEEEE")
        p._p.get_or_add_pPr().append(shd)
        p.paragraph_format.left_indent = Cm(0.3)
        spacing(p, after=0 if i < len(text.strip("\n").split("\n")) - 1 else 120)


def caption(text):
    p = doc.add_paragraph()
    add_runs(p, text, size=9, color=GREY)
    p.runs[0].bold = True
    spacing(p, before=40, after=160)
    return p


def table(title, headers, rows, widths_cm, font=9.5):
    global _tab
    _tab += 1
    cap = doc.add_paragraph()
    add_runs(cap, f"Table {_tab}. {title}", size=9, color=GREY)
    cap.runs[0].bold = True
    spacing(cap, before=60, after=60)
    cap.paragraph_format.keep_with_next = True

    t = doc.add_table(rows=1 + len(rows), cols=len(headers))
    tblPr = t._tbl.tblPr
    borders = OxmlElement("w:tblBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        e = OxmlElement(f"w:{edge}"); e.set(qn("w:val"), "single"); e.set(qn("w:sz"), "4"); e.set(qn("w:color"), "auto")
        borders.append(e)
    tblPr.append(borders)
    total = sum(widths_cm)
    tblW = tblPr.find(qn("w:tblW"))
    if tblW is None:
        tblW = OxmlElement("w:tblW"); tblPr.append(tblW)
    tblW.set(qn("w:type"), "dxa"); tblW.set(qn("w:w"), str(int(total * 567)))
    layout = OxmlElement("w:tblLayout"); layout.set(qn("w:type"), "fixed"); tblPr.append(layout)
    # LibreOffice reads column widths from tblGrid, Word from tcW: set both.
    for col, w in zip(t._tbl.tblGrid.findall(qn("w:gridCol")), widths_cm, strict=True):
        col.set(qn("w:w"), str(int(w * 567)))

    for r, values in enumerate([headers] + rows):
        row = t.rows[r]
        trPr = row._tr.get_or_add_trPr()
        trPr.append(OxmlElement("w:cantSplit"))
        if r == 0:
            trPr.append(OxmlElement("w:tblHeader"))
        for c, value in enumerate(values):
            cell = row.cells[c]
            cell.width = Cm(widths_cm[c])
            tcPr = cell._tc.get_or_add_tcPr()
            mar = OxmlElement("w:tcMar")
            for side, w in (("top", 40), ("left", 90), ("bottom", 40), ("right", 90)):
                m = OxmlElement(f"w:{side}"); m.set(qn("w:type"), "dxa"); m.set(qn("w:w"), str(w)); mar.append(m)
            tcPr.append(mar)
            p = cell.paragraphs[0]
            spacing(p, before=0, after=0)
            if len(rows) <= 12 and r < len(rows):
                p.paragraph_format.keep_with_next = True  # keep short tables on one page
            if r == 0:
                shd = OxmlElement("w:shd"); shd.set(qn("w:val"), "clear"); shd.set(qn("w:color"), "auto"); shd.set(qn("w:fill"), NAVY)
                tcPr.append(shd)
                add_runs(p, str(value), size=font, color="FFFFFF", bold=True)
            else:
                add_runs(p, str(value), size=font)
    after = doc.add_paragraph(); spacing(after, after=60)
    return t


def figure(path, width_cm, text):
    global _fig
    _fig += 1
    p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.add_run().add_picture(str(path), width=Cm(width_cm))
    spacing(p, before=60, after=0)
    p.paragraph_format.keep_with_next = True
    c = caption(f"Figure {_fig}. {text}")
    c.alignment = WD_ALIGN_PARAGRAPH.CENTER


def kill_rate(ev, strat):
    m = ev["mutants"]
    return round(100 * sum(x["strategies"][strat]["kills"] for x in m) / (ev["runs"] * len(m)))


def killed_any(ev, strat):
    return sum(x["strategies"][strat]["kills"] > 0 for x in ev["mutants"])


def killed_all(ev, strat):
    return sum(x["strategies"][strat]["kills"] == ev["runs"] for x in ev["mutants"])


# ----------------------------------------------------------------- title block
p = doc.add_paragraph(); add_runs(p, "CMPE 411 | AI-Driven Software Testing and Quality Assurance", size=10, color=ORANGE, bold=True); spacing(p, after=60)
p = doc.add_paragraph(); add_runs(p, "CSV Guard: LLM-Seeded Fuzzing of a Strict CSV Parser", size=20, color=NAVY, bold=True); spacing(p, after=80)
p = doc.add_paragraph(); add_runs(p, "Term project report | Topic 44 | AI element H: fuzzing with Hypothesis, seeded by LLM-generated inputs", size=11, color=GREY)
pBdr = OxmlElement("w:pBdr"); b = OxmlElement("w:bottom")
for k, v in (("val", "single"), ("color", "CCCCCC"), ("sz", "6"), ("space", "6")):
    b.set(qn(f"w:{k}"), v)
pBdr.append(b); p._p.get_or_add_pPr().append(pBdr); spacing(p, after=240)

h2("Cover information")
table("Cover information", ["Field", "Your entry"], [
    ["Name and student number", "Sidar Ürey, 124200062"],
    ["Application under test", "csvguard: a strict CSV parser (own code, Python) and its command-line tool"],
    ["AI element (A to G, or own)", "H: fuzzing with Hypothesis, seeded by LLM-generated inputs (topic 44)"],
    ["Repository link", "https://github.com/sidarurey/CMPE411-CSVParser"],
    ["Date", "29 November 2026"],
], [5.5, 10.4], font=10)

# ----------------------------------------------------------------- 1
h2("1. Application under test")
para("The application under test is **csvguard**, a small CSV parser I wrote in Python (113 statements) together with "
     "a command-line tool. `parse_csv(text)` turns a string into a list of rows of strings; "
     "`python -m csvguard [file] [--compact]` reads a file or standard input and prints the rows as JSON. "
     "The parser is a four-state machine (START, UNQUOTED, QUOTED, AFTER_QUOTE) and is deliberately *strict*: "
     "where many CSV readers silently guess, csvguard raises `CSVParseError` with a line and column.")
para("I chose a parser because its correctness can be stated precisely (nine written rules, R1 to R9, in "
     "`docs/requirements.md`) and because parsers are a classic target for fuzzing: the input space is huge, and "
     "the interesting inputs (a quote one character too early, a CR without LF) are rare in random text. That makes it "
     "a good place to ask whether LLM-generated seeds really help a fuzzer.")
table("Written requirements under test (docs/requirements.md)", ["Id", "Requirement"], [
    ["R1", "A comma separates cells; n commas give n + 1 cells; empty cells are kept; rows may differ in length."],
    ["R2", "A cell may be wrapped in double quotes; inside quotes, commas, LF, CR and CRLF are data."],
    ["R3", "Inside a quoted cell, two double quotes decode to one double quote."],
    ["R4", "Outside quotes, LF, CRLF and CR each end one record; no other character (U+2028, vertical tab) does."],
    ["R5", "All other characters are data: no trimming, no Unicode normalization, no header or type detection."],
    ["R6", "Empty input gives no records; a blank line gives one empty cell; a final separator adds no record."],
    ["R7", "Malformed quoting raises CSVParseError with a 1-based line and column (quote in unquoted cell, unterminated quote, text after a closing quote)."],
    ["R8", "parse_csv accepts only str; other types raise TypeError."],
    ["R9", "CLI: strict UTF-8 from file or stdin, one leading BOM removed in both cases, JSON on stdout; on any input error a message on stderr, empty stdout, exit status 2."],
], [1.2, 14.7], font=9)
para("**In scope:** cell splitting, quoting and escaping, the three record separators, empty and blank input, error "
     "detection and error locations, and the CLI (file and stdin, UTF-8 decoding, byte-order mark, JSON output, exit codes). "
     "**Out of scope:** other delimiters, header detection, type conversion, very large files and resource limits, "
     "and spreadsheet conventions such as formula injection.")

# ----------------------------------------------------------------- 2
h2("2. Test strategy")
bullet("**Test levels.** (1) *Unit* tests call `parse_csv` directly; this is where the logic and the risk are. "
       "(2) *Integration* tests start the CLI as a real subprocess and check exit code, standard output and standard "
       "error, because decoding bytes and printing JSON happen only there. (3) *Property and fuzz* tests run "
       "Hypothesis-generated inputs against oracles; they are the AI element and look for cases nobody wrote down.")
bullet("**Quality characteristics.** The focus is *functional suitability* (correct rows, correct rejection) and "
       "*reliability / robustness* (no crash other than `CSVParseError` on any input, deterministic results, "
       "same result regardless of terminal locale). Usability is touched only through error messages with a line "
       "and column. Performance and security are not tested.")
bullet("**Risks.** The main risks, highest first: (a) silent data corruption, e.g. a quoted comma that splits a cell "
       "or an escaped quote that is decoded twice; (b) accepting malformed input instead of rejecting it, so errors "
       "travel downstream; (c) wrong record boundaries with CR and CRLF; (d) wrong error locations; (e) the CLI "
       "decoding the same bytes differently from a file and from a pipe. Risks (a) to (e) are covered. Not covered: "
       "performance on large inputs, memory exhaustion, and behaviour that depends on a specific spreadsheet program.")

# ----------------------------------------------------------------- 3
h2("3. Test design")
para("Four techniques from the course are applied. Every parametrized case has a pytest id that starts with the "
     "requirement it checks (for example `R7-column-after-leading-comma`), so a failing test points to a rule. "
     "The full tables are in `docs/test_design.md` and the traceability matrix in `docs/traceability.md`.")

h3("3.1 Equivalence partitioning and boundary value analysis")
table("Requirements, techniques and the tests that implement them (excerpt)",
      ["Requirement", "Technique", "Test values", "Test function"], [
    ["R1 commas separate cells", "EP + BVA", "`a,b,c` · `,b` · `a,` · `,,` · `x`", "`test_valid_equivalence_classes`, `test_boundary_values`"],
    ["R2/R3 quoting and escaped quotes", "EP + BVA", "`\"a,b\",c` · `\"\"` · `\"\"\"\"` · `\"\"\"a\"`", "`test_valid_equivalence_classes`, `test_boundary_values`"],
    ["R4 LF, CR, CRLF end a record", "BVA", "`a\\r` (CR is last char) · `a\\r\\r` · `a\\n\\rb`", "`test_boundary_values`"],
    ["R6 empty / blank / final separator", "EP + BVA", "`\"\"` → `[]` · `\\n` → `[[\"\"]]` · with and without final LF", "`test_boundary_values`"],
    ["R7 malformed quoting is rejected", "EP (3 invalid classes)", "`a\"b,c` · `\"unfinished` · `\"a\"x,b`", "`test_invalid_equivalence_classes_raise`"],
    ["R7 error location is exact", "BVA", "`\"` (1,2) · `\"\"\"` (1,4) · `\"a\\r\\nb\"x` (2,3) · `,\"a\"x` (1,5)", "`test_error_location_boundaries`"],
    ["R8 only str is accepted", "EP (invalid)", "`None`, `b\"a,b\"`, `42`, `[\"a,b\"]`", "`test_R8_non_string_input_is_rejected…`"],
], [3.3, 2.1, 4.5, 6.0], font=8.5)
para("In code, each design table is one parametrize list. The id carries the requirement, so the test report itself is the "
     "traceability evidence:")
code("BOUNDARIES = [\n"
     "    case(\"R4-CR-as-last-character\", \"a\\r\", [[\"a\"]]),\n"
     "    case(\"R3-cell-is-one-escaped-quote\", '\"\"\"\"', [['\"']]),\n"
     "    ...\n"
     "]\n"
     "@pytest.mark.parametrize((\"source\", \"expected\"), BOUNDARIES)\n"
     "def test_boundary_values(source, expected):\n"
     "    assert parse_csv(source) == expected")
para("The boundaries follow the data: the number of characters between separators (0 or 1), the number of quotes "
     "in a cell (2, 3 and 4 quotes are three different classes: empty, unterminated, one literal quote), and the "
     "position of a quote (last character of an unquoted cell, first character after a closing quote).")

h3("3.2 State transition testing")
para("The parser *is* a state machine, so state transition testing is the most natural technique (Figure 1). "
     "Four states and five events give 20 state/event pairs. Each test input drives the machine into the source "
     "state with as few characters as possible and then fires exactly one event, so a failure names one transition "
     "(`tests/test_state_transitions.py`, ids T01 to T20).")
figure(FIG / "state_machine.png", 15.5, "Parser state machine with the 19 feasible transitions; red edges raise CSVParseError.")
para("19 pairs are feasible and all 19 are covered (100 % transition coverage; 3 of them lead to an error). One pair is "
     "**infeasible**: AFTER_QUOTE + quote. A quote directly after a quote is consumed in QUOTED as an escape, so the "
     "machine never reaches AFTER_QUOTE with a quote next. This is documented by a test instead of being left out "
     "silently: `\"a\"\"` stays in QUOTED and ends as *unterminated*.")

h3("3.3 Decision table for the command-line tool")
table("CLI decision table (excerpt; full table D1 to D9 in docs/test_design.md)",
      ["Rule", "Source", "Content", "BOM", "Expected exit / stdout / stderr"], [
    ["D1, D3", "file, stdin", "valid UTF-8", "no", "0 / JSON rows / empty"],
    ["D2, D4", "file, stdin", "valid UTF-8", "yes", "0 / **same rows, BOM removed** / empty"],
    ["D6", "stdin, `LC_ALL=C`", "non-ASCII", "–", "0 / UTF-8 JSON / empty"],
    ["D7", "file, stdin", "malformed CSV", "–", "2 / empty / message with line and column"],
    ["D8", "file, stdin", "invalid UTF-8", "–", "2 / empty / `csvguard: … utf-8 …`"],
    ["D9", "missing file", "–", "–", "2 / empty / `No such file`"],
], [1.5, 2.8, 2.6, 1.2, 7.8], font=8.5)
para("The table combines four conditions (source, content, BOM, `--compact`). Because a file and a pipe must give the "
     "same answer, every content rule is tested for **both** sources (`@pytest.mark.parametrize(\"source\", [\"file\", \"stdin\"])`). "
     "This symmetry found the two defects described in section 7.")

# ----------------------------------------------------------------- 4
h2("4. Automation")
bullet("**Tools.** *pytest* (parametrize turns every design table into one test function; markers `unit`, `integration`, "
       "`fuzz` select levels), *Hypothesis* (property-based testing and fuzzing with shrinking), *pytest-cov* "
       "(branch coverage), Graphviz/matplotlib only for report figures. Python's standard `csv` module serves as an "
       "independent reference implementation. GitHub Actions runs the suite on Python 3.10 to 3.14, plus a ruff lint job, on every push.")
bullet("**Structure.** `csvguard/` is the application. `tests/` contains one file per technique or level. `fuzzing/` "
       "holds the reusable parts of the AI element: `strategies.py` (input generators) and `oracles.py` (pass/fail "
       "decisions). `ai/` holds the prompts, the reviewed seed corpus and `review_seeds.py`. `tools/evaluate.py` is the "
       "mutation analysis. Test data lives next to the tests as parametrize tables; the only data file is the seed corpus.")
bullet("**Independence and determinism.** Tests share no state; CLI tests use `tmp_path` and a fresh subprocess with "
       "`LC_ALL=C`. Hypothesis runs with `derandomize=True` and no example database, so every run gives the same "
       "result. The suite was run three times in a row and once on a fresh Python 3.12 environment: 148 passed each time; CI is green on Python 3.10 to 3.14.")
bullet("**Locators.** There is no user interface, so no UI locators are used.")
para("How to run (repeated from the README; fresh install and run took 7 seconds):")
code("python -m venv .venv && source .venv/bin/activate\npython -m pip install -r requirements.txt\npytest                                  # 148 passed\npython tools/evaluate.py                # hand-written mutants (about 25 s)\npython tools/run_mutmut.py              # 245 mutmut mutants (about 4 min)")

# ----------------------------------------------------------------- 5
n_r1 = sum(1 for s in seeds if s.get("round") == 1)
n_r2 = sum(1 for s in seeds if s.get("round") == 2)
n_kept = sum(1 for s in seeds if s["decision"] == "kept")
n_rej = sum(1 for s in seeds if s["decision"] == "rejected")

h2("5. AI element")
para("Topic 44 asks for *fuzzing with Hypothesis, seeded by LLM-generated inputs*. In this project the LLM does one job: "
     "it proposes concrete CSV inputs **with expected results**. Everything after that is classical testing (Figure 2).")
figure(FIG / "pipeline.png", 16.0, "How LLM output enters the test suite. Only reviewed seeds reach the fuzzer; the oracles never come from the LLM.")
bullet(f"**Generation.** Two rounds. Round 1 (Codex assistant, 23 Nov 2026): {n_r1} textbook cases. Round 2 (Claude Opus 5.5 "
       f"in Claude Code, default settings, 29 Nov 2026): {n_r2} \"hard\" cases that a careless implementation gets wrong. "
       "Both prompts are stored verbatim in `ai/seed_prompt.md`. The key part of the round-2 prompt:")
code("Now suggest 25-30 additional inputs that a careless CSV implementation would\n"
     "get wrong: characters that look like separators or quotes but are not\n"
     "(Unicode line separators, vertical tab, typographic quotes, semicolons),\n"
     "invisible characters (NUL, BOM, combining accents, emoji modifiers), quote\n"
     "placement one character before or after a legal position, CR versus CRLF at\n"
     "the end of input ... Mark any case where the rules do not decide the answer.")
bullet(f"**Review.** `ai/review_seeds.py` compares, for each candidate, the LLM's expectation, the parser's answer and the answer "
       f"of Python's `csv` module. A human then records *kept* or *rejected* with a reason in `ai/seed_corpus.json`: "
       f"{n_kept} kept, {n_rej} rejected. `tests/test_seed_corpus.py` turns every decision into a test.")
bullet("**Integration into fuzzing.** Kept seeds are used twice: every seed is attached as an exact Hypothesis "
       "`@example`, and the `llm_seeded` strategy takes a random seed and applies 0 to 4 mutations (insert, delete, "
       "replace, duplicate a slice, splice with another seed) using CSV-special tokens. Nine properties (F1 to F9) run "
       "on these inputs: no unexpected exception, **differential** comparison with `csv.reader(strict=True)`, "
       "**round trip** through `csv.writer`, a **metamorphic** relation (one extra final LF changes nothing), "
       "error location inside the input, generated tables that must survive write-then-parse, and three properties added after the mutmut run (F7 to F9, section 6.3).")
def show(s):
    """Python-style escapes for invisible characters only; quotes stay readable."""
    out = []
    for ch in s:
        if ch == "\n":
            out.append("\\n")
        elif ch == "\r":
            out.append("\\r")
        elif ord(ch) < 32 or ord(ch) in (0xFEFF, 0x2028, 0x2029) or 0x200B <= ord(ch) <= 0x200F:
            out.append(f"\\u{ord(ch):04x}")
        else:
            out.append(ch)
    return "".join(out)


def llm_said(s):
    if "expected_error" in s:
        return "error: " + s["expected_error"]
    return json.dumps(s["expected"], ensure_ascii=False)


pick = ["quote inside unquoted text", "text after closing quote", "byte-order mark at start of string",
        "Unicode line separator is not a record separator", "typographic quotes are data",
        "space before opening quote", "quote after Turkish letter", "CR after closing quote at end"]
by_name = {s["name"]: s for s in seeds}
rows = []
for name in pick:
    s = by_name[name]
    review = s["review"].removeprefix("WRONG expectation. ")
    reason = review.split(". ")[0].rstrip(".") + "."
    rows.append([f"R{s['round']}", f"`{show(s['input'])}`", llm_said(s), s["decision"], reason])
table("Examples of reviewed seeds (all 41 in ai/review_report.md)", ["Rd.", "Input", "LLM expected", "Decision", "Reason"],
      rows, [0.9, 3.0, 3.6, 1.6, 6.8], font=8)

para("**Example.** The kept seed `\"a\"\\r` (CR after a closing quote at the very end) is mutated by one *insert* to "
     "`\"a\"\\r\\r`. The differential oracle compares csvguard (`[['a'], ['']]`) with stdlib csv (`[['a'], []]`); the "
     "only difference is the documented blank-line rule, so the property passes. On mutant M03 (CR followed by CR "
     "treated as CRLF) the same input gives `[['a']]`, the row counts differ, and Hypothesis reports and shrinks the failure.")

# ----------------------------------------------------------------- 6
h2("6. Validation and critical evaluation")
para("I validated the AI element on two questions: **(1) is the LLM output correct?** and **(2) does it make the "
     "fuzzer better than fuzzing without it?** Question 2 uses mutation analysis: 20 hand-written faults in "
     f"`parser.py` (`tools/evaluate.py`), each fuzzed by four input strategies with {ev2['budget']} examples per "
     f"campaign and {ev2['runs']} campaigns with different random seeds, i.e. 100 campaigns per strategy.")

h3("6.1 Was the LLM output correct?")
table("Seed review results (ai/review_report.md)", ["Round", "Model", "Candidates", "Wrong expectations", "Kept", "Rejected"], [
    ["1", "Codex assistant", str(n_r1), "2 (15 %)", "11", "2"],
    ["2", "Claude Opus 5.5", str(n_r2), "1 (4 %)", "27", "1"],
    ["Total", "", str(len(seeds)), "3 (7 %)", str(n_kept), str(n_rej)],
], [1.4, 3.6, 2.4, 3.4, 1.8, 2.0], font=9)
para("All three wrong expectations have the same root cause: the model filled a gap with the behaviour of *other* CSV "
     "tools instead of the rule it was given. `a\"b,c` was expected to parse as `a\"b` (stdlib csv and Excel do this; "
     "R7 forbids it). `\"value\" tail,next` was expected to merge into `value tail`. In round 2, `\\ufeffa,b` was expected "
     "to lose its byte-order mark at the API level, which would have moved BOM handling from the CLI (R9) into the parser. "
     "Each of these would have become a **wrong oracle** if it had been kept. Disagreement with stdlib csv was *not* a "
     "reason to reject: two kept round-2 seeds differ from csv by design.")

h3("6.2 Did the seeds make fuzzing better?")
s_rows = []
names = [("random_text", "random Unicode text", "no"), ("csv_alphabet", "hand-picked CSV characters", "no"),
         ("seeds_only", "LLM seeds, unmutated", "yes"), ("llm_seeded", "LLM seeds + mutation (used in suite)", "yes")]
for key, label, ai in names:
    s_rows.append([label, ai, f"{killed_any(ev2, key)}/20", f"{killed_all(ev2, key)}/20", f"{kill_rate(ev1, key)} %", f"{kill_rate(ev2, key)} %"])
s_rows.append(["unit + state-transition tests", "no", f"{sum(m['unit_tests_kill'] for m in ev2['mutants'])}/20", "–",
               f"{sum(m['unit_tests_kill'] for m in ev1['mutants'])}/20 killed", "–"])
table("Mutation analysis: 20 mutants, 5 campaigns of 300 examples each", ["Input strategy", "AI?", "Killed (any)", "Killed (every run)", "Kill rate it. 1", "Kill rate it. 2"],
      s_rows, [5.0, 1.1, 2.0, 2.4, 2.6, 2.6], font=8.5)
m_rows = []
v1_by = {m["id"]: m for m in ev1["mutants"]}
for m in ev2["mutants"]:
    def cell(key, m=m):
        s = m["strategies"][key]
        med = s["median_examples_to_kill"]
        return f"{s['kills']}/{s['runs']}" + (f" ({med:g})" if med is not None else "")
    unit = ("killed" if m["unit_tests_kill"] else "survived")
    if v1_by[m["id"]]["unit_tests_kill"] != m["unit_tests_kill"]:
        unit += " (it. 1: survived)"
    m_rows.append([m["id"], m["description"].replace(" (likely equivalent)", " (equivalent)"), unit,
                   cell("random_text"), cell("csv_alphabet"), cell("seeds_only"), cell("llm_seeded")])
table("Per-mutant results, iteration 2: kills / campaigns (median examples to first failure)",
      ["Id", "Injected fault", "Unit tests", "random", "CSV alph.", "seeds", "LLM-seeded"],
      m_rows, [1.0, 5.6, 2.3, 1.6, 1.8, 1.7, 1.9], font=7.5)
figure(FIG / "kill_rate.png", 14.5, "Share of the 100 campaigns per strategy that killed their mutant, before and after the oracle fix.")
para(f"**Where the AI helped.** Against plain random text, the LLM-seeded fuzzer kills about three times as many mutants "
     f"({kill_rate(ev2, 'llm_seeded')} % vs {kill_rate(ev2, 'random_text')} %). Random Unicode almost never contains a quote "
     "next to a comma or a CRLF, so it cannot reach most of the state machine. When a mutant needs a structured input, "
     "the seeds find it at once: M14 and M19 in a median of 1 example, M15 (AFTER_QUOTE comma does not clear the cell) "
     "in 9 examples in 5/5 campaigns, while the CSV alphabet needed 108 and failed in 2 of 5 campaigns.")
para(f"**Where it did not help.** The honest baseline is not random text but a one-line, hand-written CSV alphabet, and it "
     f"is almost as strong ({kill_rate(ev2, 'csv_alphabet')} % vs {kill_rate(ev2, 'llm_seeded')} %, both 17/20 mutants). Most of the gain "
     "comes from domain knowledge (\"use quotes, commas, CR and LF\"), not from the LLM. The seeds alone (no mutation) miss M13 "
     "entirely: the LLM writes *nice* examples, not hostile ones. Mutation also makes some kills slower (M11: median 47 "
     "examples vs 15 with unmutated seeds) because many mutated inputs become malformed and stop early.")
para("**Where it misled me.** The first mutation run (iteration 1) showed that a green fuzz run proved less than I thought. "
     "Mutant M12 (\"empty input returns one empty row\") passed every fuzzer: my differential oracle removed all blank rows "
     "before comparing with stdlib csv and so could not see the difference. I fixed the oracle to compare row counts "
     "(iteration 2: M12 killed in 5/5 campaigns by three strategies). The same run showed a gap in my *own* tests: M13 "
     "(wrong column after a leading comma) survived every hand-written unit test and was caught only by the fuzzer's "
     "location oracle, so I added two boundary cases. Two mutants (M04, M08) remain invisible to every fuzzer: stdlib csv "
     "accepts a quote inside an unquoted cell, so the reference oracle is blind there, and the location oracle only checks "
     "bounds, not the exact line. Only the unit tests kill them. M20 is an equivalent mutant. Finally, the first CI run on Python 3.10 failed "
     "3 fuzz properties although csvguard was right: in 3.10 `csv.reader` rejects NUL and `csv.writer` leaves a lone CR "
     "unquoted. The *reference oracle itself* changes between Python versions, so the round trip now uses a small "
     "version-independent writer (`oracles.to_csv`) and the NUL case is documented as deviation 3.")
para("**What I would not trust the AI to do without a human.** (1) Decide expected results: 3 of 41 were wrong and all three "
     "looked plausible. (2) Judge whether the fuzzing is good enough: the quality of a fuzzer is limited by its oracle, and only "
     "mutation analysis revealed the blind spots. The LLM is useful for *ideas* (U+2028, typographic quotes, NUL, BOM were not "
     "in my own tests), but not as an oracle.")
h3("6.3 Tool-generated mutants (mutmut)")
mm = json.loads((ROOT / "docs" / "mutmut_results.json").read_text(encoding="utf-8"))
def mm_row(sel):
    from collections import Counter
    c = Counter(mm["runs"][sel].values())
    det = c["killed"] + c["timeout"]
    return [str(c["killed"]), str(c["timeout"]), str(c["survived"]), f"{det}/{mm['mutants']} ({100 * det / mm['mutants']:.1f} %)"]
table("mutmut: every mutant mutmut can generate for parser.py, three test selections (docs/mutmut_results.md)",
      ["Test selection", "Killed", "Timeout", "Survived", "Detected (score)"], [
    ["Unit tests only (no AI)"] + mm_row("unit"),
    ["Fuzz tests only (LLM-seeded + random)"] + mm_row("fuzz"),
    ["Whole suite"] + mm_row("all"),
], [5.6, 1.8, 1.8, 2.0, 4.7], font=9)
para("The 20 hand-written mutants above may reflect faults I already had in mind, so I also let mutmut generate every "
     f"mutant it can ({mm['mutants']}). All 14 survivors of the whole suite are **equivalent**: 9 change the variable "
     "`record_started` and 3 the condition that uses it (the variable is redundant, so mutation testing also exposed dead "
     "logic), one sets `state = None` (the `else` branch then acts like AFTER_QUOTE) and one removes the empty-input "
     "shortcut, which changes nothing. So **every non-equivalent mutant (231/231) is detected**. 194 mutants are found by "
     "both unit and fuzz tests, 30 only by the unit tests and **7 only by the fuzz tests**: fuzzing is weaker than the "
     "designed tests on its own (82 % vs 91 %) but not redundant.")
para("The first mutmut run was more humbling: 26 survivors, 12 of them real gaps. 4 changed an error message and survived "
     "because `pytest.raises(match=...)` performs a regex *search*, so `\"XXquote inside an unquoted fieldXX\"` still "
     "matched; the tests now compare the whole message. 2 turned the letter X into a record separator inside quotes or after "
     "a closing quote, and 6 broke line or column counting in branches that no location test reached. I added 8 boundary "
     "cases and three properties: F7 (plain text is one cell), F8 (the error position after any quoted content, computed "
     "independently from the input) and F9 (any character after a closing quote is an error). Mutation analysis, not the "
     "green test run, was what showed these weaknesses.")
para("**Threats to validity.** The comparison of input strategies (section 6.2) uses only the 20 hand-written mutants; the "
     "mutmut run removes that bias for the suite score but not for the strategy ranking. The round-2 model could see the parser source, so its 4 % error "
     "rate is probably optimistic. Five campaigns per cell is small, but the ranking (random far below seeds-only, below CSV "
     "alphabet ≈ LLM-seeded) was the same in both iterations.")

# ----------------------------------------------------------------- 7
h2("7. Results")
table("Tests per level (pytest -m <marker>)", ["Level", "Files", "Tests", "Result"], [
    ["Unit", "test_parser.py, test_state_transitions.py, test_seed_corpus.py", "122", "122 passed"],
    ["Integration", "test_cli.py (subprocess), test_cli_inprocess.py", "17", "17 passed"],
    ["Property / fuzz", "test_fuzz.py (9 properties × 300 examples; F1-F5 also run the 38 kept seeds)", "9", "9 passed"],
    ["Total", "", "148", "148 passed in about 2 s"],
], [2.6, 8.4, 1.4, 3.5], font=9)
para("Branch coverage: `parser.py` 100 % (113 statements, 42 branches), CLI 94 % (the only uncovered line is the "
     "`if __name__ == \"__main__\"` guard, which runs in the subprocess tests). With the *thorough* profile "
     "(5,000 examples per each of the 9 properties, about 45,000 inputs) no property failed. The differential campaign in `tools/differential_campaign.py` (30,000 "
     "inputs over the alphabet `a b , \" \\r \\n space x`) found no difference from stdlib csv apart from the two documented ones.")
para("**Defects found.** The parser itself had no defect that the suite could find. The CLI had two, both found by the "
     "file/stdin symmetry in the decision table (rules D4 and D8 failed on the original code) and both fixed:")
bullet("**Defect 1.** *Failure:* `printf '\\xef\\xbb\\xbfa,b' | python -m csvguard` printed `[[\"\\ufeffa\", \"b\"]]`, while the same "
       "bytes from a file printed `[[\"a\", \"b\"]]`. *Defect:* only the file branch decoded with `utf-8-sig`; stdin used "
       "`sys.stdin.read()`. *Likely error:* the README promise \"BOM files are accepted\" was implemented for one input path only.")
bullet("**Defect 2.** *Failure:* invalid UTF-8 on stdin (`a,\\xff`) was printed as `\"\\ufffd\"` with exit code 0; from a file the "
       "same bytes gave exit code 2. *Defect:* text-mode stdin silently replaced undecodable bytes. *Likely error:* assuming that "
       "`sys.stdin` decodes like `Path.read_text`. *Fix:* both paths now read bytes and decode with strict `utf-8-sig`; output is "
       "written as UTF-8 bytes so a C locale cannot break it either.")
para("**Known limitations.** Two mutant classes (M04, M08) are only caught by example-based tests, not by fuzzing; no "
     "performance, memory or very large input tests; the stdlib csv oracle shares some assumptions with my parser, so a defect "
     "that both have in common would not be found; the comparison of input strategies uses 20 hand-written mutants (mutmut covers only the suite score).")

# ----------------------------------------------------------------- 8
h2("8. Reflection")
para("The most useful lesson was that a fuzzer is only as good as its oracle. My first fuzz suite passed 100 % of the time, "
     "and that felt like evidence; mutation analysis showed that it could not see three of twenty injected faults at all. "
     "The second lesson was about baselines: comparing the AI element with random text made it look excellent (3×), comparing "
     "it with a simple hand-made alphabet made its real contribution visible (a few percentage points and faster kills on "
     "structured faults). I also learned that the LLM's errors are not random: they are *plausible conventions from other tools*, "
     "which is exactly what a human reviewer is most likely to accept without thinking.")
para("With two more weeks I would (1) repeat the strategy comparison of section 6.2 on the mutmut mutants instead of my own 20, "
     "(2) add a second, independent reference oracle (for example a grammar-based parser) to close the M04 blind spot, "
     "(3) run the seed prompt blind through an API with several models and compare their error rates, and (4) add "
     "performance tests for large files.")

# ----------------------------------------------------------------- 9
h2("9. AI usage statement").paragraph_format.page_break_before = True
table("AI tools used", ["Tool", "What you used it for", "How you checked the result"], [
    ["Codex assistant", "Round-1 seed inputs and expectations (13 candidates); help with the first version of the parser and tests",
     "Every seed reviewed against the written rules and stdlib csv (review_seeds.py); 2 rejected; code covered by the test suite"],
    ["Claude Opus 5.5 (Claude Code)", "Round-2 seed inputs (28 candidates); repository review; CLI defect fixes; restructuring tests by technique; fuzzing strategies, oracles and mutation tool; drafting documentation and this report",
     "Seeds reviewed like round 1 (1 rejected); code checked by running the suite, coverage, mutation analysis and by reading it line by line; report numbers generated from the repository"],
], [3.3, 6.3, 6.3], font=9)
para("I confirm that I can explain every part of this submission.", after=60)
sig = doc.add_paragraph()
sig.add_run("Signature: ")
sig.add_run().add_picture(str(FIG / "signature.png"), height=Cm(1.5))
para("Sidar Ürey, 124200062")

doc.save(OUT)
print("wrote", OUT)
