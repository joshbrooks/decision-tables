"""Reading a dataclass as the columns of a table: one question for each field."""

from collections.abc import Iterable, Iterator
from contextlib import AbstractContextManager
from dataclasses import dataclass, fields, is_dataclass
from datetime import date, datetime
from decimal import Context, Decimal, localcontext
from enum import Enum, EnumType, Flag
from functools import cache
from itertools import pairwise
from types import NoneType, UnionType
from typing import (
    Annotated,
    Any,
    Literal,
    TypeAliasType,
    TypeIs,
    Union,
    cast,
    get_args,
    get_origin,
    get_type_hints,
)

from decision_tables.conditions import Condition, Limit, OneOf, Range, Value, words

#: What to use for a type that cannot be a question.
_INSTEAD: dict[Any, str] = {float: "Decimal", str: "an Enum or a Literal", datetime: "date"}


@dataclass(frozen=True, slots=True)
class Question:
    """What a field asks, in words for the reader of the table.

    ``within`` limits a number or date to the answers that can happen, so the checks do not ask for
    rules about the others.
    """

    text: str
    within: Range | None = None


@dataclass(frozen=True, slots=True)
class ChoiceColumn:
    """A question answered by one of a fixed list of values."""

    name: str
    question: str
    values: tuple[Value, ...]

    @property
    def accepts(self) -> str:
        """What a condition on this column can be, for error messages."""
        return f"{', '.join(map(repr, self.values))}, or one_of(...)"

    def allows(self, value: object) -> bool:
        return any(type(value) is type(choice) and value == choice for choice in self.values)

    def can_be_asked(self, condition: Condition) -> bool:
        """Whether the condition is the right kind to ask of this column."""
        return self.allows(condition)

    def one_from_each_piece(self, conditions: Iterable[Condition]) -> tuple[Value, ...]:
        return self.values

    def values_to_compare(self, conditions: Iterable[Condition]) -> tuple[Value, ...]:
        return self.values


@dataclass(frozen=True, slots=True)
class RangeColumn:
    """A question answered by a number or a date.

    The limits used in the rules cut the answers into pieces: each limit, and each stretch before,
    between and after them. Every value in a piece meets the same conditions, so one value stands
    for them all.
    """

    name: str
    question: str
    kind: type[int] | type[Decimal] | type[date]
    within: Range
    can_be_blank: bool

    @property
    def accepts(self) -> str:
        """What a condition on this column can be, for error messages."""
        kind = self.kind.__name__
        blank = " None," if self.can_be_blank else ""
        return f"{kind}, a range of {kind},{blank} or one_of(...)"

    def allows(self, value: object) -> bool:
        if value is None:
            return self.can_be_blank
        return self._is_right_kind(value) and value in self.within

    def can_be_asked(self, condition: Condition) -> bool:
        """Whether the condition is the right kind to ask of this column."""
        if condition is None:
            return self.can_be_blank
        if isinstance(condition, Range):
            limits = (condition.low, condition.high)
            return all(limit is None or self._is_right_kind(limit) for limit in limits)
        return self._is_right_kind(condition)

    def one_from_each_piece(self, conditions: Iterable[Condition]) -> tuple[Value, ...]:
        """One value from every piece."""
        limits = self._limits(conditions)
        return self._answers([*limits, *self._between(limits)])

    def values_to_compare(self, conditions: Iterable[Condition]) -> tuple[Value, ...]:
        """One value from every piece, and the values right beside each limit."""
        limits = self._limits(conditions)
        with _exact(limits):
            # For a Decimal, a hundredth of the last digit used: 0.01 beside 5, 0.001 beside 2.5.
            step = Decimal(1).scaleb(-_places(limits) - 2) if self.kind is Decimal else 1
            beside = [number for limit in limits for number in (limit - step, limit + step)]
        return self._answers([*limits, *self._between(limits), *beside])

    def _is_right_kind(self, value: object) -> TypeIs[Limit]:
        if self.kind is date:
            return isinstance(value, date) and not isinstance(value, datetime)
        if isinstance(value, Decimal):
            return self.kind is Decimal and value.is_finite()
        return isinstance(value, int) and not isinstance(value, bool)

    def _limits(self, conditions: Iterable[Condition]) -> list[int | Decimal]:
        """Every limit in the conditions, in order. Dates become day numbers."""
        found = {
            _number(limit)
            for condition in (self.within, *conditions)
            for limit in _limits_of(condition)
        }
        return sorted(found)

    def _between(self, limits: list[int | Decimal]) -> list[int | Decimal]:
        """A value in every stretch before, between and after the limits, unless it is empty."""
        if not limits:
            return [date(2000, 1, 1).toordinal() if self.kind is date else 0]
        with _exact(limits):
            whole = self.kind is not Decimal
            middles = [
                (low + high) // 2 if whole else (Decimal(low) + high) / 2
                for low, high in pairwise(limits)
            ]
            return [limits[0] - 1, *middles, limits[-1] + 1]

    def _answers(self, numbers: Iterable[int | Decimal]) -> tuple[Value, ...]:
        """The numbers as answers this column allows, in order, with the blank last."""
        values = (self._answer(number) for number in sorted(set(numbers)))
        allowed = [value for value in values if value is not None and value in self.within]
        return (*allowed, None) if self.can_be_blank else tuple(allowed)

    def _answer(self, number: int | Decimal) -> Limit | None:
        if self.kind is Decimal:
            return Decimal(number)
        if self.kind is int:
            return int(number)
        in_calendar = date.min.toordinal() <= number <= date.max.toordinal()
        return date.fromordinal(int(number)) if in_calendar else None


type Column = ChoiceColumn | RangeColumn


@cache
def read_columns(case: type) -> tuple[Column, ...]:
    """One column for each field of the dataclass, in order."""
    name = case.__name__
    if not is_dataclass(case):
        raise TypeError(f"{name} must be a dataclass, with one field for each question")
    if hidden := [field.name for field in fields(case) if not field.init]:
        raise TypeError(f"{name}.{hidden[0]} has init=False, so no case can be made with it")
    try:
        hints = get_type_hints(case, include_extras=True)
        columns = tuple(
            _read_column(f"{name}.{field.name}", field.name, hints[field.name])
            for field in fields(case)
        )
    except NameError as error:
        error.add_note(f"{name} must be able to find the types of its fields when it runs")
        raise
    if not columns:
        raise TypeError(f"{name} has no fields, so there is nothing to ask")
    return columns


def _read_column(where: str, name: str, hint: Any) -> Column:
    kind, question, can_be_blank = _read_hint(where, hint)
    if question is None:
        raise TypeError(f'{where} needs a question: Annotated[..., Question("...")]')
    if kind is int or kind is Decimal or kind is date:
        within = question.within or Range()
        column = RangeColumn(name, question.text, kind, within, can_be_blank)
        if not column.can_be_asked(within):
            raise TypeError(f"{where}: within does not fit the field's type")
        if not column.one_from_each_piece(()):
            raise ValueError(f"{where}: nothing is {words(within)}")
        return column
    values = _choices(where, kind)
    if question.within is not None:
        raise TypeError(f"{where}: within is only for numbers and dates")
    blank = (None,) if can_be_blank and None not in values else ()
    return ChoiceColumn(name, question.text, (*values, *blank))


def _read_hint(where: str, hint: Any) -> tuple[Any, Question | None, bool]:
    """The plain type, its question, and whether it can be blank, however they are nested."""
    question: Question | None = None
    can_be_blank = False
    while True:
        if isinstance(hint, TypeAliasType):
            hint = hint.__value__
        elif get_origin(hint) is Annotated:
            hint, *details = get_args(hint)
            # The last one is the outermost: Python joins nested Annotated types into one.
            found = (detail for detail in reversed(details) if isinstance(detail, Question))
            question = question or next(found, None)
        elif get_origin(hint) in (Union, UnionType):
            kinds = [kind for kind in get_args(hint) if kind is not NoneType]
            if len(kinds) != 1:
                raise TypeError(f"{where} can have only one type, with or without None")
            hint, can_be_blank = kinds[0], True
        else:
            return hint, question, can_be_blank


def _choices(where: str, kind: Any) -> tuple[Value, ...]:
    if kind is bool:
        return (True, False)
    if get_origin(kind) is Literal:
        return get_args(kind)
    if isinstance(kind, EnumType) and not issubclass(kind, Flag):
        members = tuple(cast(type[Enum], kind))
        if members:
            return members
    advice = _INSTEAD.get(kind, "bool, an Enum, a Literal, int, Decimal or date")
    raise TypeError(f"{where} cannot be {getattr(kind, '__name__', kind)}: use {advice}")


def each_part(condition: Condition) -> Iterator[Condition]:
    """The condition itself, or every option of a ``one_of``."""
    if isinstance(condition, OneOf):
        for option in condition.options:
            yield from each_part(option)
    else:
        yield condition


def _limits_of(condition: Condition) -> Iterator[Limit]:
    for part in each_part(condition):
        ends = (part.low, part.high) if isinstance(part, Range) else (part,)
        yield from (end for end in ends if isinstance(end, int | Decimal | date))


def _number(limit: Limit) -> int | Decimal:
    return limit.toordinal() if isinstance(limit, date) else limit


def _places(limits: Iterable[int | Decimal]) -> int:
    """The most digits any limit has after the decimal point, or 0."""
    exponents = [Decimal(limit).as_tuple().exponent for limit in limits]
    return max([0, *(-exponent for exponent in exponents if isinstance(exponent, int))])


def _exact(limits: Iterable[int | Decimal]) -> AbstractContextManager[Context]:
    """Decimal arithmetic with enough digits that nothing near these limits is rounded."""
    before_the_point = max([0, *(Decimal(limit).adjusted() for limit in limits)])
    return localcontext(prec=before_the_point + _places(limits) + 5)
