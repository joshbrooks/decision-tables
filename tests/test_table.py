from collections.abc import Hashable
from enum import StrEnum

import pytest

from decision_tables import (
    DecisionTable,
    Disagreement,
    HitPolicy,
    Input,
    NoRuleMatches,
    Problem,
    ProblemKind,
    Rule,
    SeveralRulesMatch,
    to_markdown,
)


class Weight(StrEnum):
    LIGHT = "Up to 5 kg"
    HEAVY = "More than 5 kg"


class Charge(StrEnum):
    FREE = "Free"
    STANDARD = "Standard"
    EXTRA = "Extra"


MEMBER = Input("member", "Is the customer a member?")
WEIGHT = Input("weight", "How heavy is the parcel?", tuple(Weight))


def delivery(*rules: Rule[Charge], policy: HitPolicy = HitPolicy.UNIQUE) -> DecisionTable[Charge]:
    return DecisionTable("Delivery charge", (MEMBER, WEIGHT), rules, policy)


COMPLETE = delivery(
    Rule({"weight": Weight.HEAVY}, Charge.EXTRA),
    Rule({"member": True, "weight": Weight.LIGHT}, Charge.FREE),
    Rule({"member": False, "weight": Weight.LIGHT}, Charge.STANDARD),
)


def delivery_charge(*, member: bool, weight: Weight) -> Charge:
    if weight is Weight.HEAVY:
        return Charge.EXTRA
    return Charge.FREE if member else Charge.STANDARD


def test_the_matching_rule_decides():
    assert COMPLETE.decide(member=True, weight=Weight.HEAVY) is Charge.EXTRA
    assert COMPLETE.decide(member=True, weight=Weight.LIGHT) is Charge.FREE


def test_a_complete_table_has_no_problems_and_agrees_with_its_function():
    assert COMPLETE.problems() == []
    assert COMPLETE.disagreements(delivery_charge) == []


def test_a_function_that_differs_is_reported_with_the_case():
    def members_pay_nothing(*, member: bool, weight: Weight) -> Charge:
        return Charge.FREE if member else delivery_charge(member=member, weight=weight)

    assert COMPLETE.disagreements(members_pay_nothing) == [
        Disagreement({"member": True, "weight": Weight.HEAVY}, Charge.EXTRA, Charge.FREE)
    ]


def test_a_gap_is_found_and_refused():
    table = delivery(
        Rule({"member": True}, Charge.FREE),
        Rule({"weight": Weight.HEAVY, "member": False}, Charge.EXTRA),
    )
    missing = {"member": False, "weight": Weight.LIGHT}
    assert table.problems() == [Problem(ProblemKind.GAP, (), missing)]
    with pytest.raises(NoRuleMatches):
        table.decide(**missing)


OVERLAPPING = (
    Rule({"member": True}, Charge.FREE),
    Rule({"weight": Weight.HEAVY}, Charge.EXTRA),
    Rule({"member": False, "weight": Weight.LIGHT}, Charge.STANDARD),
)


def test_an_overlap_is_a_problem_unless_the_first_rule_decides():
    both: dict[str, Hashable] = {"member": True, "weight": Weight.HEAVY}
    assert delivery(*OVERLAPPING).problems() == [Problem(ProblemKind.OVERLAP, (1, 2), both)]
    with pytest.raises(SeveralRulesMatch):
        delivery(*OVERLAPPING).decide(**both)
    first = delivery(*OVERLAPPING, policy=HitPolicy.FIRST)
    assert first.problems() == []
    assert first.decide(**both) is Charge.FREE


def test_a_rule_hidden_by_earlier_ones_is_unreachable():
    table = delivery(
        Rule({}, Charge.STANDARD), Rule({"member": True}, Charge.FREE), policy=HitPolicy.FIRST
    )
    assert table.problems() == [Problem(ProblemKind.UNREACHABLE, (2,), None)]


@pytest.mark.parametrize("when", [{"members": True}, {"weight": "Heavy"}])
def test_a_rule_that_could_never_match_is_refused(when: dict[str, Hashable]):
    with pytest.raises(ValueError, match="rule 1"):
        delivery(Rule(when, Charge.FREE))


def test_two_inputs_with_one_name_are_refused():
    with pytest.raises(ValueError, match="same name"):
        DecisionTable("Twice", (MEMBER, MEMBER), (Rule({}, Charge.FREE),))


def test_a_case_must_be_complete_and_possible():
    with pytest.raises(TypeError):
        COMPLETE.decide(member=True)
    with pytest.raises(ValueError, match="never"):
        COMPLETE.decide(member=True, weight="Heavy")


def test_markdown():
    assert to_markdown(COMPLETE) == (
        "**Delivery charge**\n\n"
        "| U | Is the customer a member? | How heavy is the parcel? | Answer |\n"
        "| --- | --- | --- | --- |\n"
        "| 1 | - | More than 5 kg | Extra |\n"
        "| 2 | Yes | Up to 5 kg | Free |\n"
        "| 3 | No | Up to 5 kg | Standard |\n"
    )
