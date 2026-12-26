"""A decision table: inputs across the top, one rule per row, an output for each rule.

Every input lists all the values it can take, so a table can be checked completely: each
combination of values is a case, and there are finitely many.
"""

from collections.abc import Callable, Hashable, Iterator, Mapping
from dataclasses import dataclass
from enum import StrEnum
from itertools import product

#: One value for every input, by input name.
type Case = Mapping[str, Hashable]


class HitPolicy(StrEnum):
    """What happens when several rules match, named as in DMN."""

    UNIQUE = "U"  # at most one rule may match
    FIRST = "F"  # the first matching rule, from the top, decides


class NoRuleMatches(LookupError):
    """The table has no answer for a case."""


class SeveralRulesMatch(LookupError):
    """A table with the UNIQUE hit policy has several answers for a case."""


@dataclass(frozen=True, slots=True)
class Input:
    """One column: a question, and every value its answer can take."""

    name: str
    question: str
    values: tuple[Hashable, ...] = (True, False)


@dataclass(frozen=True, slots=True)
class Rule[Output]:
    """One row. An input missing from ``when`` does not matter to this rule."""

    when: Case
    then: Output


class ProblemKind(StrEnum):
    GAP = "gap"  # no rule matches the case
    OVERLAP = "overlap"  # several rules match the case, and the hit policy is UNIQUE
    UNREACHABLE = "unreachable"  # the rule never decides any case


@dataclass(frozen=True, slots=True)
class Problem:
    """``rules`` are row numbers, counted from 1. ``case`` is None for an unreachable rule."""

    kind: ProblemKind
    rules: tuple[int, ...]
    case: Case | None


@dataclass(frozen=True, slots=True)
class Disagreement[Output]:
    """A case where the table and the function it describes give different answers."""

    case: Case
    table: Output
    function: Output


@dataclass(frozen=True, slots=True)
class DecisionTable[Output]:
    title: str
    inputs: tuple[Input, ...]
    rules: tuple[Rule[Output], ...]
    hit_policy: HitPolicy = HitPolicy.UNIQUE

    def __post_init__(self) -> None:
        allowed = {column.name: column.values for column in self.inputs}
        if len(allowed) != len(self.inputs):
            raise ValueError(f"{self.title!r}: two inputs have the same name")
        for number, rule in enumerate(self.rules, start=1):
            for name, value in rule.when.items():
                if name not in allowed:
                    raise ValueError(f"{self.title!r}: rule {number} uses unknown input {name!r}")
                if value not in allowed[name]:
                    raise ValueError(f"{self.title!r}: rule {number}: {name} is never {value!r}")

    def decide(self, **case: Hashable) -> Output:
        """The output for one case, which must give every input a value it can take."""
        if case.keys() != {column.name for column in self.inputs}:
            raise TypeError(f"{self.title!r} needs {[column.name for column in self.inputs]}")
        for column in self.inputs:
            if case[column.name] not in column.values:
                raise ValueError(f"{self.title!r}: {column.name} is never {case[column.name]!r}")
        matching = self._matching(case)
        if not matching:
            raise NoRuleMatches(f"{self.title!r}: no rule matches {case}")
        if len(matching) > 1 and self.hit_policy is HitPolicy.UNIQUE:
            raise SeveralRulesMatch(f"{self.title!r}: rules {matching} all match {case}")
        return self.rules[matching[0] - 1].then

    def cases(self) -> Iterator[dict[str, Hashable]]:
        """Every combination of input values."""
        for values in product(*(column.values for column in self.inputs)):
            yield {column.name: value for column, value in zip(self.inputs, values, strict=True)}

    def problems(self) -> list[Problem]:
        """Every gap, overlap and rule that never decides. An empty list means a complete table."""
        found: list[Problem] = []
        reached: set[int] = set()
        for case in self.cases():
            matching = self._matching(case)
            if not matching:
                found.append(Problem(ProblemKind.GAP, (), case))
            elif len(matching) > 1 and self.hit_policy is HitPolicy.UNIQUE:
                found.append(Problem(ProblemKind.OVERLAP, tuple(matching), case))
            reached.update(matching if self.hit_policy is HitPolicy.UNIQUE else matching[:1])
        never = set(range(1, len(self.rules) + 1)) - reached
        found += [Problem(ProblemKind.UNREACHABLE, (number,), None) for number in sorted(never)]
        return found

    def disagreements(self, function: Callable[..., Output]) -> list[Disagreement[Output]]:
        """Every case where ``function``, called with the case as keywords, answers differently.

        A gap or an overlap raises, as in ``decide``: check ``problems`` first.
        """
        answers = ((case, self.decide(**case), function(**case)) for case in self.cases())
        return [Disagreement(*answer) for answer in answers if answer[1] != answer[2]]

    def _matching(self, case: Case) -> list[int]:
        """The numbers of the rules that match, counted from 1."""
        return [
            number
            for number, rule in enumerate(self.rules, start=1)
            if all(case[name] == value for name, value in rule.when.items())
        ]
