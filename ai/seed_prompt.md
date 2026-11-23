# Prompt used to draft fuzzing seeds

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

Model: Codex assistant (model build not exposed in this interface)
Generated during project preparation: 23 November 2026
