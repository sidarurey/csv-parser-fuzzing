"""A small strict parser for comma-separated text.

The parser implements the common RFC 4180 quoting rules while accepting LF,
CRLF, and CR record separators. It preserves field whitespace and embedded
newlines. It intentionally does not infer headers or coerce field values.
"""

from __future__ import annotations


class CSVParseError(ValueError):
    """Raised when the input violates the parser's CSV quoting rules."""

    def __init__(self, message: str, line: int, column: int) -> None:
        self.line = line
        self.column = column
        super().__init__(f"{message} at line {line}, column {column}")


def parse_csv(text: str) -> list[list[str]]:
    """Parse CSV text into rows of strings.

    Empty input returns no rows. A blank physical line is a one-cell row with
    an empty value. A final record separator does not create an extra row.
    Malformed quoting raises :class:`CSVParseError` with a one-based location.
    """
    if not isinstance(text, str):
        raise TypeError("text must be a str")
    if text == "":
        return []

    START, UNQUOTED, QUOTED, AFTER_QUOTE = range(4)
    state = START
    rows: list[list[str]] = []
    row: list[str] = []
    field: list[str] = []
    record_started = False
    i = 0
    line = 1
    column = 1
    length = len(text)

    def newline_width(index: int) -> int:
        if text[index] == "\r" and index + 1 < length and text[index + 1] == "\n":
            return 2
        return 1

    def finish_record() -> None:
        nonlocal row, field, state, record_started
        row.append("".join(field))
        rows.append(row)
        row = []
        field = []
        state = START
        record_started = False

    while i < length:
        char = text[i]

        if state == START:
            if char == ",":
                row.append("")
                record_started = True
                i += 1
                column += 1
            elif char == '"':
                state = QUOTED
                record_started = True
                i += 1
                column += 1
            elif char in "\r\n":
                finish_record()
                width = newline_width(i)
                i += width
                line += 1
                column = 1
            else:
                field.append(char)
                state = UNQUOTED
                record_started = True
                i += 1
                column += 1

        elif state == UNQUOTED:
            if char == ",":
                row.append("".join(field))
                field = []
                state = START
                i += 1
                column += 1
            elif char in "\r\n":
                finish_record()
                width = newline_width(i)
                i += width
                line += 1
                column = 1
            elif char == '"':
                raise CSVParseError("quote inside an unquoted field", line, column)
            else:
                field.append(char)
                i += 1
                column += 1

        elif state == QUOTED:
            if char == '"':
                if i + 1 < length and text[i + 1] == '"':
                    field.append('"')
                    i += 2
                    column += 2
                else:
                    state = AFTER_QUOTE
                    i += 1
                    column += 1
            else:
                field.append(char)
                if char == "\r" and i + 1 < length and text[i + 1] == "\n":
                    field.append("\n")
                    i += 2
                    line += 1
                    column = 1
                elif char in "\r\n":
                    i += 1
                    line += 1
                    column = 1
                else:
                    i += 1
                    column += 1

        else:  # AFTER_QUOTE
            if char == ",":
                row.append("".join(field))
                field = []
                state = START
                i += 1
                column += 1
            elif char in "\r\n":
                finish_record()
                width = newline_width(i)
                i += width
                line += 1
                column = 1
            else:
                raise CSVParseError(
                    "unexpected character after a closing quote", line, column
                )

    if state == QUOTED:
        raise CSVParseError("unterminated quoted field", line, column)

    if record_started or row or field or state in (UNQUOTED, AFTER_QUOTE):
        finish_record()

    return rows
