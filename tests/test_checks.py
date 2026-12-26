"""Finding what a table misses, and where a function differs from it."""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from itertools import pairwise
from typing import Annotated

import pytest
from delivery import DELIVERY, Charge, Parcel, delivery, delivery_charge, parcel
from hypothesis import given
from hypothesis import strategies as st

from decision_tables import (
    DecisionTable,
    Disagreement,
    HitPolicy,
    Problem,
    ProblemKind,
    Question,
    Range,
    Rule,
    assert_describes,
    at_least,
    at_most,
    between,
    disagreements,
    less_than,
    more_than,
    one_of,
    problems,
)


@dataclass(frozen=True)
class Count:
    n: Annotated[int, Question("How many?")]


@dataclass(frozen=True)
class Day:
    day: Annotated[date | None, Question("Which day?")]


@dataclass(frozen=True)
class Amount:
    x: Annotated[Decimal, Question("How much?")]


def test_a_complete_table_that_agrees_with_its_function():
    assert problems(DELIVERY) == []
    assert disagreements(DELIVERY, delivery_charge) == []
    assert_describes(DELIVERY, delivery_charge)


def test_a_gap_between_two_ranges_is_found():
    table = DecisionTable("x", Amount, (Rule({"x": less_than(5)}, 1), Rule({"x": more_than(5)}, 2)))
    [gap] = problems(table)
    assert gap == Problem(ProblemKind.GAP, (), Amount(Decimal(5)))
    assert str(gap) == "no rule matches Amount(x=Decimal('5'))"


def test_two_ranges_that_share_a_limit_overlap():
    table = DecisionTable("x", Amount, (Rule({"x": at_most(5)}, 1), Rule({"x": at_least(5)}, 2)))
    [overlap] = problems(table)
    assert overlap == Problem(ProblemKind.OVERLAP, (1, 2), Amount(Decimal(5)))
    assert str(overlap) == "rules 1, 2 all match Amount(x=Decimal('5'))"


def test_an_overlap_is_no_problem_when_the_first_rule_decides():
    rules = (Rule({"x": at_most(5)}, 1), Rule({"x": at_least(5)}, 2))
    assert problems(DecisionTable("x", Amount, rules, HitPolicy.FIRST)) == []


def test_a_rule_hidden_by_earlier_ones_is_found():
    rules = (Rule({"x": at_most(5)}, 1), Rule({}, 2), Rule({"x": more_than(7)}, 3))
    [hidden] = problems(DecisionTable("x", Amount, rules, HitPolicy.FIRST))
    assert hidden == Problem(ProblemKind.UNREACHABLE, (3,), None)
    assert str(hidden) == "rule 3 never decides"


def test_whole_numbers_and_dates_have_neighbours_but_decimals_have_values_between():
    assert (
        problems(
            DecisionTable("n", Count, (Rule({"n": at_most(4)}, 1), Rule({"n": at_least(5)}, 2)))
        )
        == []
    )
    leap = (
        Rule({"day": at_most(date(2028, 2, 28))}, 1),
        Rule({"day": at_least(date(2028, 3, 1))}, 2),
        Rule({"day": None}, 3),
    )
    assert [p.case for p in problems(DecisionTable("day", Day, leap))] == [Day(date(2028, 2, 29))]
    table = DecisionTable("x", Amount, (Rule({"x": at_most(4)}, 1), Rule({"x": at_least(5)}, 2)))
    assert [p.case for p in problems(table)] == [Amount(Decimal("4.5"))]


def test_a_forgotten_blank_is_a_gap():
    table = DecisionTable("day", Day, (Rule({"day": at_most(date.max)}, 1),))
    assert [p.case for p in problems(table)] == [Day(None)]


def test_a_question_no_rule_asks_still_gets_an_answer():
    for case in (Count, Day, Amount):
        assert problems(DecisionTable("any", case, (Rule({}, 1),))) == []


def test_a_gap_beyond_a_huge_or_tiny_limit_is_found():
    huge, tiny = Decimal("1E300"), Decimal("1E-300")
    assert len(problems(DecisionTable("x", Amount, (Rule({"x": at_most(huge)}, 1),)))) == 1
    rules = (Rule({"x": at_most(0)}, 1), Rule({"x": at_least(tiny)}, 2))
    [gap] = problems(DecisionTable("x", Amount, rules))
    assert gap.case is not None
    assert 0 < gap.case.x < tiny


def test_a_gap_between_two_nearly_equal_limits_is_found():
    just_above = Decimal("5." + "0" * 60 + "1")
    rules = (Rule({"x": at_most(5)}, 1), Rule({"x": at_least(just_above)}, 2))
    [gap] = problems(DecisionTable("x", Amount, rules))
    assert gap.case is not None
    assert 5 < gap.case.x < just_above


def test_very_long_numbers_are_not_rounded():
    limit = Decimal("1" + "0" * 40)
    table = DecisionTable(
        "x", Amount, (Rule({"x": at_most(limit)}, 1), Rule({"x": more_than(limit)}, 2))
    )
    assert problems(table) == []
    assert len(disagreements(table, lambda amount: 1 if amount.x < limit else 2)) == 1


def free_below(limit: str) -> Callable[[Parcel], Charge]:
    """The delivery function with its weight limit moved."""

    def charge(parcel: Parcel) -> Charge:
        light = parcel.weight <= Decimal(limit)
        return Charge.EXTRA if not light else Charge.FREE if parcel.member else Charge.STANDARD

    return charge


@pytest.mark.parametrize(
    ("rule", "missed"),
    [(more_than(date.min), date.min), (less_than(date.max), date.max)],
)
def test_the_first_and_last_day_of_the_calendar_are_tried(rule: Range, missed: date):
    table = DecisionTable("day", Day, (Rule({"day": rule}, 1), Rule({"day": None}, 2)))
    assert [p.case for p in problems(table)] == [Day(missed)]


def test_a_combination_the_dataclass_refuses_is_named():
    @dataclass(frozen=True)
    class Period:
        first: Annotated[bool, Question("?")]
        last: Annotated[bool, Question("?")]

        def __post_init__(self) -> None:
            if self.first and self.last:
                raise ValueError("not both")

    with pytest.raises(ValueError, match="not both") as error:
        problems(DecisionTable("x", Period, (Rule({}, 1),)))
    assert "Period from {'first': True, 'last': True}" in error.value.__notes__[0]


def test_an_equal_answer_agrees_though_it_is_another_object():
    table = DecisionTable("n", Count, (Rule({}, Count(1)),))
    assert disagreements(table, lambda _: Count(1)) == []


def test_a_function_with_a_limit_slightly_off_is_found():
    assert disagreements(DELIVERY, free_below("5.005")) == []  # between two values tried
    [first, _] = disagreements(DELIVERY, free_below("5.01"))
    assert first == Disagreement(parcel(True, "5.01"), 1, Charge.EXTRA, Charge.FREE)
    assert {d.case.weight for d in disagreements(DELIVERY, free_below("4.99"))} == {Decimal(5)}


@pytest.mark.parametrize(
    ("limit", "nearly"), [("2.5", "2.501"), ("1" + "0" * 40, "1" + "0" * 40 + ".01")]
)
def test_the_values_tried_beside_a_limit_are_finer_than_its_last_digit(limit: str, nearly: str):
    rules = (Rule({"x": at_most(Decimal(limit))}, 1), Rule({"x": more_than(Decimal(limit))}, 2))
    table = DecisionTable("x", Amount, rules)
    [found] = disagreements(table, lambda amount: 1 if amount.x <= Decimal(nearly) else 2)
    assert found.case == Amount(Decimal(nearly))


def test_the_value_just_below_a_limit_is_tried():
    table = DecisionTable("x", Amount, (Rule({"x": less_than(5)}, 1), Rule({"x": at_least(5)}, 2)))
    [found] = disagreements(table, lambda amount: 1 if amount.x < Decimal("4.99") else 2)
    assert found.case == Amount(Decimal("4.99"))


def test_the_limit_with_the_most_digits_sets_how_fine_the_values_are():
    rules = (Rule({"x": between(0, Decimal("2.5"))}, 1), Rule({"x": more_than(Decimal("2.5"))}, 2))
    table = DecisionTable("x", Amount, (*rules, Rule({"x": less_than(0)}, 1)))
    [found] = disagreements(table, lambda amount: 1 if amount.x <= Decimal("2.501") else 2)
    assert found.case == Amount(Decimal("2.501"))


def test_the_middle_between_two_limits_is_tried():
    table = DecisionTable(
        "x",
        Count,
        (Rule({"n": between(0, 100)}, 1), Rule({"n": one_of(less_than(0), more_than(100))}, 2)),
    )
    differs_at_50 = disagreements(table, lambda c: 3 if c.n == 50 else 1 if 0 <= c.n <= 100 else 2)
    assert [d.case for d in differs_at_50] == [Count(50)]


def test_the_failure_message_names_the_case_the_rule_and_both_outputs():
    with pytest.raises(AssertionError) as failure:
        assert_describes(DELIVERY, free_below("4.99"))
    assert str(failure.value) == (
        "'Delivery charge' does not describe charge:\n"
        "  Parcel(member=True, weight=Decimal('5')): "
        "rule 2 says <Charge.FREE: 'Free'>, the function says <Charge.EXTRA: 'Extra'>\n"
        "  Parcel(member=False, weight=Decimal('5')): "
        "rule 3 says <Charge.STANDARD: 'Standard'>, the function says <Charge.EXTRA: 'Extra'>"
    )


def test_the_failure_message_reports_an_incomplete_table_before_comparing():
    with pytest.raises(AssertionError, match="no rule matches"):
        assert_describes(delivery(Rule({"member": True}, Charge.FREE)), delivery_charge)


@pytest.mark.parametrize(("books", "last"), [(10, "function says 0"), (11, "  and 1 more")])
def test_a_long_failure_message_is_cut_short(books: int, last: str):
    @dataclass(frozen=True)
    class Books:
        n: Annotated[int, Question("How many?", within=between(1, books))]

    table = DecisionTable("n", Books, tuple(Rule({"n": n}, n) for n in range(1, books + 1)))
    with pytest.raises(AssertionError) as failure:
        assert_describes(table, lambda _: 0)
    lines = str(failure.value).splitlines()
    assert len(lines) == min(books, 11) + 1
    assert lines[-1].endswith(last)


def test_an_error_in_the_function_says_which_case_it_was():
    def broken(_: Parcel) -> Charge:
        raise KeyError("price")

    with pytest.raises(KeyError) as error:
        disagreements(DELIVERY, broken)
    assert "'Delivery charge'" in error.value.__notes__[0]
    assert "Parcel(member=True" in error.value.__notes__[0]


# For any table of ranges, not only the ones above.


def ranges(numbers: st.SearchStrategy[int]) -> st.SearchStrategy[Range]:
    one_sided = st.one_of(
        *(st.builds(make, numbers) for make in (less_than, at_most, more_than, at_least))
    )
    two_sided = st.tuples(numbers, numbers).map(lambda pair: between(min(pair), max(pair)))
    return one_sided | two_sided


small = st.integers(-5, 5)
tenths = st.integers(-50, 50).map(lambda n: Decimal(n) / 10)
policies = st.sampled_from(HitPolicy)


@given(st.lists(ranges(small), max_size=4), policies)
def test_the_problems_are_those_that_trying_every_number_finds(
    found: list[Range], policy: HitPolicy
):
    table = DecisionTable("n", Count, tuple(Rule({"n": each}, 1) for each in found), policy)
    matching = [table.matching_rules(Count(n)) for n in range(-8, 9)]
    by_kind = {kind: [p for p in problems(table) if p.kind is kind] for kind in ProblemKind}
    unique = policy is HitPolicy.UNIQUE
    assert bool(by_kind[ProblemKind.GAP]) == ([] in matching)
    assert {p.rules for p in by_kind[ProblemKind.OVERLAP]} == {
        tuple(m) for m in matching if len(m) > 1 and unique
    }
    deciding = {number for m in matching for number in (m if unique else m[:1])}
    assert {p.rules[0] for p in by_kind[ProblemKind.UNREACHABLE]} == set(
        range(1, len(found) + 1)
    ) - deciding


@st.composite
def rows_side_by_side(draw: st.DrawFn) -> DecisionTable[Amount, int]:
    """Ranges that cover every number, except that each limit may be in both, one or neither."""
    cuts = sorted(draw(st.sets(tenths, min_size=1, max_size=4)))
    before = [draw(st.sampled_from([less_than, at_most]))(cuts[0])]
    middle = [
        between(low, high, includes_low=draw(st.booleans()), includes_high=draw(st.booleans()))
        for low, high in pairwise(cuts)
    ]
    after = [draw(st.sampled_from([more_than, at_least]))(cuts[-1])]
    rules = [Rule({"x": each}, number) for number, each in enumerate([*before, *middle, *after])]
    return DecisionTable("x", Amount, tuple(rules))


@given(rows_side_by_side(), tenths | st.decimals(-7, 7, places=3))
def test_a_number_with_no_answer_or_two_is_always_a_reported_problem(
    table: DecisionTable[Amount, int], number: Decimal
):
    kinds = {problem.kind for problem in problems(table)}
    matching = table.matching_rules(Amount(number))
    assert matching or ProblemKind.GAP in kinds
    assert len(matching) < 2 or ProblemKind.OVERLAP in kinds
    if not kinds:
        table.decide(Amount(number))
