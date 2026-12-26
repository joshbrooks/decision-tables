"""Checking that a table is complete, and that it says what a function does."""

from collections.abc import Callable, Iterator
from dataclasses import dataclass
from enum import StrEnum
from itertools import product

from decision_tables.conditions import Condition, Value
from decision_tables.table import DecisionTable, HitPolicy

#: How many findings ``assert_describes`` prints before it only counts the rest.
_SHOWN = 10

_EVERY_CASE = "the checks need every combination of answers to be possible"


class ProblemKind(StrEnum):
    GAP = "gap"  # no rule matches the case
    OVERLAP = "overlap"  # several rules match the case, and only one may
    UNREACHABLE = "unreachable"  # the rule never decides any case


@dataclass(frozen=True, slots=True)
class Problem[Case]:
    """``rules`` are row numbers, counted from 1. ``case`` is None for an unreachable rule."""

    kind: ProblemKind
    rules: tuple[int, ...]
    case: Case | None

    def __str__(self) -> str:
        numbers = ", ".join(map(str, self.rules))
        match self.kind:
            case ProblemKind.GAP:
                return f"no rule matches {self.case}"
            case ProblemKind.OVERLAP:
                return f"rules {numbers} all match {self.case}"
            case _:
                return f"rule {numbers} never decides"


@dataclass(frozen=True, slots=True)
class Disagreement[Case, Output]:
    """A case where the table and the function give different outputs."""

    case: Case
    rule: int
    table: Output
    function: Output

    def __str__(self) -> str:
        return (
            f"{self.case}: rule {self.rule} says {self.table!r}, "
            f"the function says {self.function!r}"
        )


def problems[Case, Output](table: DecisionTable[Case, Output]) -> list[Problem[Case]]:
    """Every gap, overlap and rule that never decides. An empty list means a complete table.

    This is exact, for numbers and dates too: it tries one case from each piece the rules' limits
    make.
    """
    pieces = [c.one_from_each_piece(_conditions_on(table, c.name)) for c in table.columns]
    found: list[Problem[Case]] = []
    deciding: set[int] = set()
    only_one = table.hit_policy == HitPolicy.UNIQUE
    for case in _cases(table, pieces):
        matching = table.matching_rules(case)
        if not matching:
            found.append(Problem(ProblemKind.GAP, (), case))
        elif only_one and len(matching) > 1:
            found.append(Problem(ProblemKind.OVERLAP, tuple(matching), case))
        deciding.update(matching if only_one else matching[:1])
    never = set(range(1, len(table.rules) + 1)) - deciding
    return found + [Problem(ProblemKind.UNREACHABLE, (rule,), None) for rule in sorted(never)]


def disagreements[Case, Output](
    table: DecisionTable[Case, Output], function: Callable[[Case], Output]
) -> list[Disagreement[Case, Output]]:
    """Every case tried where ``function`` gives another output than the table.

    Every combination of choices is tried. For numbers and dates it tries each limit in the rules,
    the values right beside it, and the middle between two limits, so a limit that only the function
    has can be missed. An incomplete table raises, as ``decide`` does: look at ``problems`` first.
    """
    values = [c.values_to_compare(_conditions_on(table, c.name)) for c in table.columns]
    found: list[Disagreement[Case, Output]] = []
    for case in _cases(table, values):
        rule = table.deciding_rule(case)
        expected = table.rules[rule - 1].then
        try:
            actual = function(case)
        except Exception as error:
            error.add_note(f"while comparing {table.title!r} with the function, for {case}")
            raise
        if actual != expected:
            found.append(Disagreement(case, rule, expected, actual))
    return found


def assert_describes[Case, Output](
    table: DecisionTable[Case, Output], function: Callable[[Case], Output]
) -> None:
    """For your tests: fail unless the table is complete and agrees with the function."""
    __tracebackhide__ = True
    findings = [str(finding) for finding in problems(table) or disagreements(table, function)]
    if findings:
        hidden = len(findings) - _SHOWN
        more = [f"and {hidden} more"] if hidden > 0 else []
        name = getattr(function, "__name__", repr(function))
        lines = [f"{table.title!r} does not describe {name}:", *findings[:_SHOWN], *more]
        raise AssertionError("\n  ".join(lines))


def _conditions_on[Case, Output](table: DecisionTable[Case, Output], name: str) -> list[Condition]:
    return [rule.when[name] for rule in table.rules if name in rule.when]


def _cases[Case, Output](
    table: DecisionTable[Case, Output], answers: list[tuple[Value, ...]]
) -> Iterator[Case]:
    """Every combination of one answer for each column."""
    names = [column.name for column in table.columns]
    for values in product(*answers):
        chosen = dict(zip(names, values, strict=True))
        try:
            case = table.case(**chosen)
        except Exception as error:
            error.add_note(f"while making a {table.case.__name__} from {chosen}: {_EVERY_CASE}")
            raise
        yield case
