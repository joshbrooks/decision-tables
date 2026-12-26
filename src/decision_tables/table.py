"""A decision table: a question for each column, and a rule with its output for each row."""

from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum

from decision_tables.conditions import Condition, Range, is_met, words
from decision_tables.questions import Column, each_part, read_columns


class HitPolicy(StrEnum):
    """What happens when several rules match, with the letters DMN uses."""

    UNIQUE = "U"  # only one rule may match
    FIRST = "F"  # the first matching rule, from the top, decides


class NoRuleMatches(LookupError):
    """The table has no answer for this case."""


class SeveralRulesMatch(LookupError):
    """The table has several answers for this case, and its hit policy allows only one."""


@dataclass(frozen=True, slots=True)
class Rule[Output]:
    """One row. ``when`` maps field names to conditions; a field left out does not matter."""

    when: Mapping[str, Condition]
    then: Output


@dataclass(frozen=True, slots=True)
class DecisionTable[Case, Output]:
    """Rules that turn a case into an output.

    ``case`` is a dataclass whose fields each carry a ``Question``. A rule that names an unknown
    field, or has a condition no answer can meet, is refused when the table is made. ``note`` is
    for the reader: what the table cannot show, such as rounding done beforehand.
    """

    title: str
    case: type[Case]
    rules: tuple[Rule[Output], ...]
    hit_policy: HitPolicy = HitPolicy.UNIQUE
    note: str = ""

    def __post_init__(self) -> None:
        HitPolicy(self.hit_policy)  # raises for anything else
        columns = {column.name: column for column in self.columns}
        for number, rule in enumerate(self.rules, start=1):
            for name, condition in rule.when.items():
                where = f"{self.title!r}, rule {number}"
                if name not in columns:
                    raise ValueError(f"{where}: {self.case.__name__} has no field {name!r}")
                _check_can_be_met(where, columns[name], condition)

    @property
    def columns(self) -> tuple[Column, ...]:
        # mypy does not see that a class can be a key of the cache.
        return read_columns(self.case)  # type: ignore[arg-type]

    def decide(self, case: Case) -> Output:
        """The output for one case.

        Raises ``NoRuleMatches`` or ``SeveralRulesMatch`` when the table is not complete, and
        ``ValueError`` when an answer in the case is one its question does not allow.
        """
        return self.rules[self.deciding_rule(case) - 1].then

    def deciding_rule(self, case: Case) -> int:
        """The number of the rule that decides, counted from 1. Raises as ``decide`` does."""
        for column in self.columns:
            value = getattr(case, column.name)
            if not column.allows(value):
                raise ValueError(f"{self.title!r}: {column.name} cannot be {value!r}")
        matching = self.matching_rules(case)
        if not matching:
            raise NoRuleMatches(f"{self.title!r}: no rule matches {case}")
        if len(matching) > 1 and self.hit_policy == HitPolicy.UNIQUE:
            raise SeveralRulesMatch(f"{self.title!r}: rules {matching} all match {case}")
        return matching[0]

    def matching_rules(self, case: Case) -> list[int]:
        """The numbers of every rule that matches, counted from 1."""
        return [
            number
            for number, rule in enumerate(self.rules, start=1)
            if all(is_met(condition, getattr(case, name)) for name, condition in rule.when.items())
        ]


def _check_can_be_met(where: str, column: Column, condition: Condition) -> None:
    for part in each_part(condition):
        if not column.can_be_asked(part):
            asked = words(part) if isinstance(part, Range) else repr(part)
            raise TypeError(f"{where}: {column.name} cannot be {asked}. Use {column.accepts}")
        if not any(is_met(part, value) for value in column.one_from_each_piece([part])):
            raise ValueError(f"{where}: {column.name} is never {words(part)}")
