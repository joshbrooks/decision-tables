"""What a rule can ask of one answer: a plain value, a range, or one of several."""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from enum import Enum

#: Something with an order, so it can be the limit of a range.
type Limit = int | Decimal | date
#: An answer to a question. None is a blank.
type Value = bool | int | Decimal | date | str | Enum | None
#: What a rule can say about an answer.
type Condition = Value | Range | OneOf


@dataclass(frozen=True, slots=True)
class Range:
    """Every number or date between two limits. A missing limit means no limit on that side.

    Usually made with ``less_than``, ``at_most``, ``more_than``, ``at_least`` or ``between``.
    """

    low: Limit | None = None
    high: Limit | None = None
    includes_low: bool = True
    includes_high: bool = True

    def __post_init__(self) -> None:
        if self.low is None or self.high is None:
            return
        if isinstance(self.low, date) != isinstance(self.high, date):
            raise TypeError(f"a range cannot run from {self.low!r} to {self.high!r}")
        one_value = self.low == self.high and self.includes_low and self.includes_high
        if not (_is_before(self.low, self.high) or one_value):
            raise ValueError(f"nothing is {words(self)}")

    def __contains__(self, value: Limit) -> bool:
        above = self.low is None or _is_before(self.low, value)
        below = self.high is None or _is_before(value, self.high)
        on_low = self.includes_low and value == self.low
        on_high = self.includes_high and value == self.high
        return (above or on_low) and (below or on_high)


@dataclass(frozen=True, slots=True)
class OneOf:
    """Any of several conditions. Usually made with ``one_of``."""

    options: tuple[Condition, ...]

    def __post_init__(self) -> None:
        if not self.options:
            raise ValueError("one_of needs at least one option")


def less_than(limit: Limit) -> Range:
    return Range(high=limit, includes_high=False)


def at_most(limit: Limit) -> Range:
    return Range(high=limit)


def more_than(limit: Limit) -> Range:
    return Range(low=limit, includes_low=False)


def at_least(limit: Limit) -> Range:
    return Range(low=limit)


def between(
    low: Limit, high: Limit, *, includes_low: bool = True, includes_high: bool = True
) -> Range:
    """From ``low`` to ``high``, both included unless you say otherwise."""
    return Range(low, high, includes_low, includes_high)


def one_of(*options: Condition) -> OneOf:
    """Any of these values or ranges, such as ``one_of(less_than(0), more_than(100))``."""
    return OneOf(options)


def is_met(condition: Condition, value: Value) -> bool:
    match condition:
        case Range():
            return isinstance(value, int | Decimal | date) and value in condition
        case OneOf(options):
            return any(is_met(option, value) for option in options)
        case _:
            return condition == value


def words(condition: Condition) -> str:
    """The condition as a person would say it: "more than 5", "Yes", "blank"."""
    match condition:
        case None:
            return "blank"
        case bool():
            return "Yes" if condition else "No"
        case Enum():
            return _enum_words(condition)
        case OneOf(options):
            return " or ".join(words(option) for option in options)
        case Range(None, None):
            return "anything"
        case Range(low, None):
            return f"{'at least' if condition.includes_low else 'more than'} {low}"
        case Range(None, high):
            return f"{'at most' if condition.includes_high else 'less than'} {high}"
        case Range(low, high) if condition.includes_low and condition.includes_high:
            return f"{low} to {high}"
        case Range(low, high):
            return f"{words(Range(low, None, condition.includes_low))} and " + words(
                Range(None, high, includes_high=condition.includes_high)
            )
        case _:
            return str(condition)


def _enum_words(member: Enum) -> str:
    """The member's ``label`` if it has one, then its value if that is text, then its name."""
    label = getattr(member, "label", None)
    # An Enum here is another member that happens to be called "label", and a method is not text.
    if label is not None and not isinstance(label, Enum) and not callable(label):
        return str(label)
    return member.value if isinstance(member.value, str) else member.name


def _is_before(first: Limit, second: Limit) -> bool:
    """``first < second``, written so the type checker sees two numbers or two dates."""
    if isinstance(first, date):
        return isinstance(second, date) and first < second
    return not isinstance(second, date) and first < second
