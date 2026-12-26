# decision-tables

Write a business rule as a table people can read, and test that it matches your code.

A decision table lists the questions a rule asks, and the answer for each combination. This library
lets you write one in Python, finds its gaps and overlaps, and checks it against the function that
does the work. The layout and words come from DMN, the standard for decision tables.

It needs Python 3.13 or newer and has no dependencies. It is not on PyPI yet, so install it from
GitHub:

```sh
uv add git+https://github.com/joshbrooks/decision-tables
```

## An example

What does it cost to deliver a parcel? Start with the questions, as a dataclass:

```python
from dataclasses import dataclass
from decimal import Decimal
from enum import StrEnum
from typing import Annotated

from decision_tables import DecisionTable, Question, Rule, at_most, more_than, to_markdown


class Charge(StrEnum):
    FREE = "Free"
    STANDARD = "Standard"
    EXTRA = "Extra"


@dataclass(frozen=True)
class Parcel:
    member: Annotated[bool, Question("Is the customer a member?")]
    weight: Annotated[Decimal, Question("How heavy is it, in kg?", within=more_than(0))]
```

Then the rules. A question that a rule leaves out does not matter to it:

```python
DELIVERY = DecisionTable(
    title="Delivery charge",
    case=Parcel,
    rules=(
        Rule({"weight": more_than(5)}, Charge.EXTRA),
        Rule({"member": True, "weight": at_most(5)}, Charge.FREE),
        Rule({"member": False, "weight": at_most(5)}, Charge.STANDARD),
    ),
)

print(to_markdown(DELIVERY))
```

**Delivery charge**

| U | Is the customer a member? | How heavy is it, in kg? | Answer |
| --- | --- | --- | --- |
| 1 | - | more than 5 | Extra |
| 2 | Yes | at most 5 | Free |
| 3 | No | at most 5 | Standard |

Ask it for an answer:

```python
print(DELIVERY.decide(Parcel(member=True, weight=Decimal(3))))
```

```text
Free
```

Or keep the function you already have, and let a test compare it with the table:

```python
from decision_tables import assert_describes


def delivery_charge(parcel: Parcel) -> Charge:
    if parcel.weight > 5:
        return Charge.EXTRA
    return Charge.FREE if parcel.member else Charge.STANDARD


def test_the_table_describes_the_function():
    assert_describes(DELIVERY, delivery_charge)
```

When they differ, the test names the parcel. It tries every yes-or-no answer and choice, and the
numbers around each limit in the table: see [what is checked](docs/what-is-checked.md).

## Read more

- [Tutorial](docs/tutorial.md): build a table, find a gap, fix it, and compare it with a function.
- [Describe code you already have](docs/describe-existing-code.md): add a table and a test to an
  existing rule.
- [What is checked](docs/what-is-checked.md): what the checks prove, and what they cannot.
- [Glossary](docs/glossary.md): the words used here, and which parts of DMN are missing.
