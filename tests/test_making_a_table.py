"""Mistakes in a table are refused when it is made, with a message that says where."""

import re
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal
from enum import Enum, Flag
from typing import Annotated, Any, Literal

import pytest
from delivery import Charge, delivery

from decision_tables import (
    DecisionTable,
    Question,
    Range,
    Rule,
    at_least,
    at_most,
    between,
    less_than,
    more_than,
    one_of,
)

NUMBER = "Use Decimal, a range of Decimal, or one_of(...)"


@pytest.mark.parametrize(
    ("when", "message"),
    [
        ({"weigth": at_most(5)}, "'Delivery charge', rule 2: Parcel has no field 'weigth'"),
        ({"weight": at_most(0)}, "'Delivery charge', rule 2: weight is never at most 0"),
        ({"weight": 0}, "'Delivery charge', rule 2: weight is never 0"),
        ({"weight": one_of(at_most(5), one_of(-1))}, "weight is never -1"),
    ],
)
def test_a_rule_that_could_never_match_is_refused(when: dict[str, Any], message: str):
    with pytest.raises(ValueError, match=re.escape(message) + "$"):
        delivery(Rule({}, Charge.FREE), Rule(when, Charge.FREE))


@pytest.mark.parametrize(
    ("when", "message"),
    [
        ({"weight": "3"}, f"'Delivery charge', rule 2: weight cannot be '3'. {NUMBER}"),
        ({"weight": True}, f"weight cannot be True. {NUMBER}"),
        ({"weight": None}, f"weight cannot be None. {NUMBER}"),
        ({"weight": (1, 2)}, f"weight cannot be (1, 2). {NUMBER}"),
        ({"weight": less_than(date.min)}, f"weight cannot be less than 0001-01-01. {NUMBER}"),
        ({"weight": one_of(at_most(5), "heavy")}, f"weight cannot be 'heavy'. {NUMBER}"),
        ({"member": 1}, "member cannot be 1. Use True, False, or one_of(...)"),
        ({"member": at_least(1)}, "member cannot be at least 1. Use True, False"),
    ],
)
def test_a_condition_of_the_wrong_kind_is_refused(when: dict[str, Any], message: str):
    with pytest.raises(TypeError, match=re.escape(message)):
        delivery(Rule({}, Charge.FREE), Rule(when, Charge.FREE))


def test_the_message_offers_none_when_the_answer_can_be_blank():
    hint = Annotated[int | None, Question("?")]
    case = _table_asking(hint).case
    with pytest.raises(TypeError, match=r"Use int, a range of int, None, or one_of\(\.\.\.\)"):
        DecisionTable("Any", case, (Rule({"answer": "3"}, "yes"),))


def test_a_range_with_nothing_in_it_is_refused():
    for low, high in ((6, 5), (Decimal("5.1"), 5), (date(2030, 1, 2), date(2030, 1, 1))):
        with pytest.raises(ValueError, match=f"nothing is {low} to {high}"):
            between(low, high)
    with pytest.raises(ValueError, match="nothing is more than 5 and at most 5"):
        between(5, 5, includes_low=False)
    with pytest.raises(ValueError, match="nothing is at least 5 and less than 5"):
        between(5, 5, includes_high=False)
    assert 5 in between(5, 5)


def test_a_range_from_a_number_to_a_date_is_refused():
    with pytest.raises(TypeError, match="cannot run from 5 to"):
        between(5, date(2030, 1, 1))


def test_no_whole_number_lies_between_neighbours():
    @dataclass(frozen=True)
    class Books:
        books: Annotated[int, Question("How many books?")]

    nothing = between(4, 5, includes_low=False, includes_high=False)
    with pytest.raises(ValueError, match="books is never more than 4 and less than 5"):
        DecisionTable("Books", Books, (Rule({"books": nothing}, "yes"),))


def _table_asking(hint: Any) -> DecisionTable[Any, str]:
    case = dataclass(frozen=True)(type("Case", (), {"__annotations__": {"answer": hint}}))
    return DecisionTable("Any", case, (Rule({}, "yes"),))


class Nothing(Enum):
    pass


class Access(Flag):
    READ = 1
    WRITE = 2


@pytest.mark.parametrize(
    ("hint", "message"),
    [
        (bool, 'Case.answer needs a question: Annotated[..., Question("...")]'),
        (Annotated[bool, "a note"], "Case.answer needs a question"),
        (Annotated[float, Question("?")], "Case.answer cannot be float: use Decimal"),
        (Annotated[str, Question("?")], "Case.answer cannot be str: use an Enum or a Literal"),
        (Annotated[datetime, Question("?")], "Case.answer cannot be datetime: use date"),
        (Annotated[bytes, Question("?")], "cannot be bytes: use bool, an Enum, a Literal, int"),
        (Annotated[Nothing, Question("?")], "Case.answer cannot be Nothing"),
        (Annotated[Access, Question("?")], "Case.answer cannot be Access"),
        (Annotated[int | bool, Question("?")], "Case.answer can have only one type"),
        (Annotated[bool, Question("?", within=at_least(1))], "within is only for numbers"),
        (Annotated[int, Question("?", within=at_least(date.min))], "within does not fit"),
        (Annotated[int, Question("?", within=at_least(Decimal("1.5")))], "within does not fit"),
    ],
)
def test_a_field_that_cannot_be_a_question_is_refused(hint: Any, message: str):
    with pytest.raises(TypeError, match=re.escape(message)):
        _table_asking(hint)


def test_a_question_nothing_can_answer_is_refused():
    nothing = Range(4, 5, includes_low=False, includes_high=False)
    with pytest.raises(ValueError, match=r"Case.answer: nothing is more than 4 and less than 5"):
        _table_asking(Annotated[int, Question("?", within=nothing)])


type YesNo = Annotated[bool, Question("Yes or no?")]
type Size = Literal["small", "large"]
type SizeOrBlank = Literal["small", "large", None]


def test_a_type_alias_can_hold_a_question_that_several_cases_share():
    [column] = _table_asking(YesNo).columns
    assert column.question == "Yes or no?"
    for hint in (Size, SizeOrBlank):
        [column] = _table_asking(Annotated[hint | None, Question("Which size?")]).columns
        assert column.one_from_each_piece([]) == ("small", "large", None)


type BrokenAlias = Annotated[Missing, Question("?")]  # pyright: ignore[reportUndefinedVariable]  # noqa: F821
type BlankOutside = Annotated[bool, Question("Yes or no?")] | None
type BlankAroundAlias = YesNo | None


@pytest.mark.parametrize("hint", [BlankOutside, BlankAroundAlias])
def test_a_shared_question_can_be_made_blank(hint: Any):
    [column] = _table_asking(hint).columns
    assert column.question == "Yes or no?"
    assert column.one_from_each_piece([]) == (True, False, None)


def test_an_outer_question_replaces_the_one_in_an_alias():
    plain = Annotated[bool, Question("Yes or no?")]
    for inner in (YesNo, plain):
        [column] = _table_asking(Annotated[inner, Question("Really?")]).columns
        assert column.question == "Really?"


def test_a_field_that_is_not_filled_in_by_the_caller_is_refused():
    @dataclass
    class Case:
        answer: Annotated[bool, Question("?")] = field(init=False)

    with pytest.raises(TypeError, match=r"Case\.answer has init=False"):
        DecisionTable("Any", Case, (Rule({}, "yes"),))


def test_a_type_that_cannot_be_found_names_the_case():
    for hint in ("Missing", BrokenAlias):
        with pytest.raises(NameError) as error:
            _table_asking(hint)
        assert "Case must be able to find the types" in error.value.__notes__[0]


def test_an_unknown_hit_policy_is_refused():
    with pytest.raises(ValueError, match="'UNIQUE' is not a valid HitPolicy"):
        delivery(policy="UNIQUE")  # pyright: ignore[reportArgumentType]


def test_one_of_nothing_is_refused():
    with pytest.raises(ValueError, match="at least one option"):
        one_of()


def test_the_case_must_be_a_dataclass_with_fields():
    @dataclass
    class Empty:
        pass

    with pytest.raises(TypeError, match="Case must be a dataclass"):
        DecisionTable("Any", type("Case", (), {}), (Rule({}, "yes"),))
    with pytest.raises(TypeError, match="Empty has no fields"):
        DecisionTable("Any", Empty, (Rule({}, "yes"),))


def test_more_than_and_less_than_leave_out_their_limit():
    assert 5 not in more_than(5)
    assert 5 not in less_than(5)
