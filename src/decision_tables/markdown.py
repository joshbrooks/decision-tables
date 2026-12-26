"""A decision table as Markdown, in the usual DMN layout."""

from collections.abc import Hashable

from decision_tables.table import DecisionTable


def _cell(value: Hashable) -> str:
    text = {True: "Yes", False: "No"}[value] if isinstance(value, bool) else str(value)
    return text.replace("|", "\\|").replace("\n", " ")


def to_markdown[Output: Hashable](table: DecisionTable[Output]) -> str:
    """The hit policy heads the first column, and "-" means the input does not matter."""
    header = [table.hit_policy.value, *(column.question for column in table.inputs), "Answer"]
    rows = [
        [
            str(number),
            *(
                _cell(rule.when[column.name]) if column.name in rule.when else "-"
                for column in table.inputs
            ),
            _cell(rule.then),
        ]
        for number, rule in enumerate(table.rules, start=1)
    ]
    lines = [[_cell(text) for text in header], ["---"] * len(header), *rows]
    return f"**{_cell(table.title)}**\n\n" + "".join(f"| {' | '.join(line)} |\n" for line in lines)
