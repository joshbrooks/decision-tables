"""The table as people read it."""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from enum import Enum
from typing import Annotated, Any

import pytest
from delivery import DELIVERY, Charge, delivery

from decision_tables import (
    DecisionTable,
    HitPolicy,
    Question,
    Range,
    Rule,
    at_least,
    between,
    less_than,
    one_of,
    to_markdown,
)


def test_a_whole_table():
    assert to_markdown(DELIVERY) == (
        "**Delivery charge**\n\n"
        "| U | Is the customer a member? | How heavy is the parcel, in kg? | Answer |\n"
        "| --- | --- | --- | --- |\n"
        "| 1 | - | more than 5 | Extra |\n"
        "| 2 | Yes | at most 5 | Free |\n"
        "| 3 | No | at most 5 | Standard |\n"
    )


class Colour(Enum):
    RED = 1


@dataclass(frozen=True)
class Everything:
    colour: Annotated[Colour | None, Question("Colour?")]
    amount: Annotated[Decimal, Question("Amount?")]
    day: Annotated[date, Question("Day?")]


def _last_row(when: dict[str, Any], output: object = "yes") -> list[str]:
    markdown = to_markdown(DecisionTable("T", Everything, (Rule(when, output),)))
    return markdown.splitlines()[-1].split(" | ")[1:]


@pytest.mark.parametrize(
    ("when", "cells"),
    [
        ({"colour": Colour.RED}, ["RED", "-", "-"]),
        ({"colour": None}, ["blank", "-", "-"]),
        ({"amount": between(1, 5)}, ["-", "1 to 5", "-"]),
        ({"amount": between(1, 5, includes_low=False)}, ["-", "more than 1 and at most 5", "-"]),
        ({"amount": between(1, 5, includes_high=False)}, ["-", "at least 1 and less than 5", "-"]),
        ({"amount": one_of(less_than(0), 7)}, ["-", "less than 0 or 7", "-"]),
        ({"amount": Range()}, ["-", "anything", "-"]),
        ({"day": at_least(date(2030, 1, 31))}, ["-", "-", "at least 2030-01-31"]),
    ],
)
def test_conditions_in_words(when: dict[str, Any], cells: list[str]):
    assert _last_row(when) == [*cells, "yes |"]


@pytest.mark.parametrize(
    ("output", "text"),
    [
        (True, "Yes"),
        (None, "blank"),
        (Colour.RED, "RED"),
        ((1, 2), "(1, 2)"),
        ("a|b\nc", "a\\|b c"),
    ],
)
def test_outputs_in_words(output: object, text: str):
    assert _last_row({}, output)[-1] == f"{text} |"


@dataclass(frozen=True)
class Delivery:
    charge: Charge
    days_to_wait: int


def test_an_output_with_several_parts_gets_a_column_for_each():
    table = DecisionTable("T", Everything, (Rule({}, Delivery(Charge.FREE, 3)),))
    header, _, row = to_markdown(table).splitlines()[2:]
    assert header.endswith("| Charge | Days to wait |")
    assert row.endswith("| Free | 3 |")


def test_two_parts_with_the_same_heading_both_get_a_column():
    @dataclass(frozen=True)
    class Rates:
        rate_a: int
        rate_A: int

    row = to_markdown(DecisionTable("T", Everything, (Rule({}, Rates(1, 2)),))).splitlines()[-1]
    assert row.endswith("| 1 | 2 |")


def test_a_dataclass_itself_can_be_an_output():
    assert "Delivery" in _last_row({}, Delivery)[-1]


@dataclass(frozen=True)
class Refusal:
    days_to_wait: int
    charge: Charge


@pytest.mark.parametrize("other", [None, Refusal(5, Charge.EXTRA)])
def test_outputs_of_different_kinds_share_one_column(other: object):
    rules: tuple[Rule[object], ...] = (Rule({}, Delivery(Charge.FREE, 3)), Rule({}, other))
    header, _, first, second = to_markdown(DecisionTable("T", Everything, rules)).splitlines()[2:]
    assert header.endswith("| Day? | Answer |")
    assert "Delivery(charge=" in first
    assert header.count("|") == first.count("|") == second.count("|")


def test_a_title_stays_on_one_line():
    table = DecisionTable("Two\nlines", Everything, (Rule({}, "yes"),))
    assert to_markdown(table).startswith("**Two lines**\n")


def test_the_hit_policy_and_a_table_without_rules():
    assert to_markdown(delivery(policy=HitPolicy.FIRST)).splitlines()[2:] == [
        "| F | Is the customer a member? | How heavy is the parcel, in kg? | Answer |",
        "| --- | --- | --- | --- |",
    ]
