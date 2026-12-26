"""The invented example most tests share: what it costs to deliver a parcel."""

from dataclasses import dataclass
from decimal import Decimal
from enum import StrEnum
from typing import Annotated

from decision_tables import DecisionTable, HitPolicy, Question, Rule, at_most, more_than


class Charge(StrEnum):
    FREE = "Free"
    STANDARD = "Standard"
    EXTRA = "Extra"


@dataclass(frozen=True)
class Parcel:
    member: Annotated[bool, Question("Is the customer a member?")]
    weight: Annotated[Decimal, Question("How heavy is the parcel, in kg?", within=more_than(0))]


def delivery(
    *rules: Rule[Charge], policy: HitPolicy = HitPolicy.UNIQUE
) -> DecisionTable[Parcel, Charge]:
    return DecisionTable("Delivery charge", Parcel, rules, policy)


DELIVERY = delivery(
    Rule({"weight": more_than(5)}, Charge.EXTRA),
    Rule({"member": True, "weight": at_most(5)}, Charge.FREE),
    Rule({"member": False, "weight": at_most(5)}, Charge.STANDARD),
)


def delivery_charge(parcel: Parcel) -> Charge:
    if parcel.weight > 5:
        return Charge.EXTRA
    return Charge.FREE if parcel.member else Charge.STANDARD


def parcel(member: bool, weight: str | int) -> Parcel:
    return Parcel(member, Decimal(weight))
