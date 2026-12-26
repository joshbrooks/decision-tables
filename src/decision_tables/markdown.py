"""A decision table as Markdown, laid out as in DMN."""

from dataclasses import fields, is_dataclass
from datetime import date
from decimal import Decimal
from enum import Enum
from typing import Any

from decision_tables.conditions import words
from decision_tables.table import DecisionTable


def to_markdown[Case, Output](table: DecisionTable[Case, Output]) -> str:
    """The table for people to read.

    The first column holds the hit policy's letter and the rule numbers, and "-" means the question
    does not matter to that rule. If every output is the same dataclass, each of its fields gets a
    column. An enum member with a ``label`` is shown by it. The table's note goes underneath.
    """
    outputs = _output_columns([rule.then for rule in table.rules])
    header = [str(table.hit_policy), *(column.question for column in table.columns)]
    header += [heading for heading, _ in outputs]
    rows = [
        [
            str(number),
            *(words(rule.when[c.name]) if c.name in rule.when else "-" for c in table.columns),
            *(texts[number - 1] for _, texts in outputs),
        ]
        for number, rule in enumerate(table.rules, start=1)
    ]
    lines = [_line(header), _line(["---"] * len(header)), *map(_line, rows)]
    note = f"\n{_one_line(table.note)}\n" if table.note.strip() else ""
    return f"**{_one_line(table.title)}**\n\n" + "\n".join(lines) + "\n" + note


def _output_columns(outputs: list[Any]) -> list[tuple[str, list[str]]]:
    """Each heading, with the text of every rule's output under it."""
    if not _are_one_dataclass(outputs):
        return [("Answer", [_text(output) for output in outputs])]
    return [
        (
            field.name.replace("_", " ").capitalize(),
            [_text(getattr(output, field.name)) for output in outputs],
        )
        for field in fields(outputs[0])
    ]


def _are_one_dataclass(outputs: list[object]) -> bool:
    kinds = {type(output) for output in outputs}
    return len(kinds) == 1 and is_dataclass(kinds.pop())


def _text(output: object) -> str:
    if output is None or isinstance(output, bool | int | Decimal | date | str | Enum):
        return words(output)
    return str(output)


def _line(cells: list[str]) -> str:
    return f"| {' | '.join(_one_line(cell).replace('|', '\\|') for cell in cells)} |"


def _one_line(text: str) -> str:
    return " ".join(text.split())
