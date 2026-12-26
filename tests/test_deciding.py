"""Asking a table for an answer."""

from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from enum import Enum
from typing import Annotated, Literal

import pytest
from delivery import DELIVERY, Charge, Parcel, delivery, parcel

from decision_tables import (
    DecisionTable,
    HitPolicy,
    NoRuleMatches,
    Question,
    Rule,
    SeveralRulesMatch,
    at_least,
    at_most,
    between,
    less_than,
    more_than,
    one_of,
)


@pytest.mark.parametrize(
    ("member", "weight", "charge"),
    [
        (True, "0.01", Charge.FREE),
        (True, "5", Charge.FREE),
        (False, "5", Charge.STANDARD),
        (True, "5.01", Charge.EXTRA),
        (False, "900", Charge.EXTRA),
    ],
)
def test_the_matching_rule_decides(member: bool, weight: str, charge: Charge):
    assert DELIVERY.decide(parcel(member, weight)) is charge


def test_the_number_of_the_deciding_rule():
    assert DELIVERY.deciding_rule(parcel(False, 1)) == 3


def test_a_case_no_rule_covers_is_refused():
    with pytest.raises(NoRuleMatches, match=r"'Delivery charge': no rule matches Parcel\(member=F"):
        delivery(Rule({"member": True}, Charge.FREE)).decide(parcel(False, 1))


OVERLAPPING = (Rule({"member": True}, Charge.FREE), Rule({"weight": more_than(5)}, Charge.EXTRA))


def test_two_matching_rules_are_refused_when_only_one_may_match():
    with pytest.raises(SeveralRulesMatch, match=r"rules \[1, 2\] all match"):
        delivery(*OVERLAPPING).decide(parcel(True, 9))


def test_the_first_matching_rule_decides_when_the_hit_policy_is_first():
    first = delivery(*OVERLAPPING, policy=HitPolicy.FIRST)
    assert first.decide(parcel(True, 9)) is Charge.FREE
    assert first.matching_rules(parcel(True, 9)) == [1, 2]


@pytest.mark.parametrize("weight", ["0", "-1", "NaN", "Infinity"])
def test_an_answer_outside_its_question_is_refused(weight: str):
    with pytest.raises(ValueError, match="weight cannot be"):
        DELIVERY.decide(parcel(True, weight))


class Shelf(Enum):
    FICTION = 1
    MAPS = 2


@dataclass(frozen=True)
class Loan:
    """One field of every kind a question can have."""

    shelf: Annotated[Shelf, Question("Which shelf?")]
    reader: Annotated[Literal["adult", "child"], Question("Who is borrowing?")]
    books: Annotated[int, Question("How many books?", within=at_least(1))]
    due: Annotated[date | None, Question("When is it due back?")]


FICTION = Loan(Shelf.FICTION, "adult", 3, date(2030, 2, 28))


@pytest.mark.parametrize(
    ("field", "condition", "matches"),
    [
        ("shelf", Shelf.FICTION, True),
        ("shelf", Shelf.MAPS, False),
        ("shelf", one_of(Shelf.MAPS, Shelf.FICTION), True),
        ("reader", "adult", True),
        ("reader", "child", False),
        ("books", 3, True),
        ("books", less_than(3), False),
        ("books", at_most(3), True),
        ("books", more_than(3), False),
        ("books", at_least(3), True),
        ("books", between(3, 5), True),
        ("books", between(1, 3), True),
        ("books", between(3, 5, includes_low=False), False),
        ("books", between(1, 3, includes_high=False), False),
        ("books", one_of(1, more_than(2)), True),
        ("due", None, False),
        ("due", date(2030, 2, 28), True),
        ("due", less_than(date(2030, 3, 1)), True),
        ("due", at_least(date(2030, 3, 1)), False),
    ],
)
def test_each_kind_of_condition(field: str, condition: object, matches: bool):
    rule = Rule({field: condition}, "yes")  # pyright: ignore[reportArgumentType]
    assert DecisionTable("Loan", Loan, (rule,)).matching_rules(FICTION) == [1] * matches


def test_a_blank_matches_only_a_condition_that_names_it():
    blank = Loan(Shelf.MAPS, "child", 1, None)
    rules = (Rule({"due": None}, "blank"), Rule({"due": at_most(date.max)}, "any date"))
    assert DecisionTable("Loan", Loan, rules).decide(blank) == "blank"


@pytest.mark.parametrize(
    ("wrong", "field"),
    [
        (Loan(Shelf.MAPS, "adult", 0, None), "books"),
        (Loan(Shelf.MAPS, "adult", True, None), "books"),
        (Loan(Shelf.MAPS, "adult", 1, datetime(2030, 1, 1)), "due"),
        (Loan(Shelf.MAPS, "Adult", 1, None), "reader"),  # pyright: ignore[reportArgumentType]
        (Loan(None, "adult", 1, None), "shelf"),  # pyright: ignore[reportArgumentType]
        (Loan(Shelf.MAPS, "adult", None, None), "books"),  # pyright: ignore[reportArgumentType]
    ],
)
def test_an_answer_of_the_wrong_kind_is_refused(wrong: Loan, field: str):
    with pytest.raises(ValueError, match=f"{field} cannot be"):
        DecisionTable("Loan", Loan, (Rule({}, "yes"),)).decide(wrong)


def test_a_whole_number_can_answer_a_decimal_question():
    assert DELIVERY.decide(Parcel(True, 5)) is Charge.FREE  # pyright: ignore[reportArgumentType]


def test_a_decimal_equals_the_same_whole_number():
    table = delivery(Rule({"weight": 5}, Charge.FREE))
    assert table.decide(Parcel(True, Decimal("5.00"))) is Charge.FREE
