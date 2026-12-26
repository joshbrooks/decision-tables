"""Mistakes the type checker must catch. Pyright fails if one of these stops being an error."""

from decimal import Decimal

from delivery import DELIVERY, Charge, Parcel

from decision_tables import Rule, assert_describes, disagreements, more_than


def takes_a_weight(weight: Decimal) -> Charge: ...


def returns_text(parcel: Parcel) -> str: ...


assert_describes(DELIVERY, takes_a_weight)  # pyright: ignore[reportArgumentType]
disagreements(DELIVERY, returns_text)  # pyright: ignore[reportArgumentType]
DELIVERY.decide("a parcel")  # pyright: ignore[reportArgumentType]
charge: int = DELIVERY.decide(Parcel(True, Decimal(1)))  # pyright: ignore[reportAssignmentType]
more_than(1.5)  # pyright: ignore[reportArgumentType]
Rule({"weight": 1.5}, Charge.FREE)  # pyright: ignore[reportArgumentType]
