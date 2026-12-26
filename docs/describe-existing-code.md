# Describe code you already have

Use this when a function already decides something, and people keep asking what the rule is. The
function stays in charge. The table explains it, and a test keeps the two the same.

## 1. Give the function one argument

A table can describe a function that takes one dataclass and returns the decision. Often the
decision is buried in code that also looks things up:

```python
from dataclasses import dataclass
from datetime import date


@dataclass
class Member:
    joined: date
    books: list[str]


def may_borrow(member: Member, today: date) -> bool:
    return len(member.books) < 6 and (today - member.joined).days >= 30
```

Split it: one part finds the facts, and one part decides.

```python
from typing import Annotated

from decision_tables import Question, at_least


@dataclass(frozen=True)
class Request:
    books: Annotated[int, Question("How many books do they have?", within=at_least(0))]
    days: Annotated[int, Question("How many days since they joined?", within=at_least(0))]


def decide_request(request: Request) -> bool:
    return request.books < 6 and request.days >= 30


def may_borrow_now(member: Member, today: date) -> bool:
    return decide_request(Request(len(member.books), (today - member.joined).days))
```

Write each question in the words of the people who will read the table.

## 2. Put the table beside the function

```python
from decision_tables import DecisionTable, Rule, at_most, less_than, to_markdown

MAY_BORROW = DecisionTable(
    title="May this member borrow another book?",
    case=Request,
    rules=(
        Rule({"days": less_than(30)}, False),
        Rule({"days": at_least(30), "books": at_most(5)}, True),
        Rule({"days": at_least(30), "books": at_least(6)}, False),
    ),
)

print(to_markdown(MAY_BORROW))
```

**May this member borrow another book?**

| U | How many books do they have? | How many days since they joined? | Answer |
| --- | --- | --- | --- |
| 1 | - | less than 30 | No |
| 2 | at most 5 | at least 30 | Yes |
| 3 | at least 6 | at least 30 | No |

## 3. Add one test

```python
from decision_tables import assert_describes


def test_the_table_describes_the_rule():
    assert_describes(MAY_BORROW, decide_request)
```

It fails when the table has a gap or an overlap, and when the function gives another answer. Read
[what is checked](what-is-checked.md) for what it cannot see: here, nothing tests the lookups in
`may_borrow_now`, so they still need tests of their own.

## If something does not fit

- **The rules are a list of exceptions, checked in order.** Pass
  `hit_policy=HitPolicy.FIRST`, and the first matching rule from the top decides.
- **Two amounts are compared with each other.** Ask for the difference: see
  [below](#comparing-two-amounts).
- **The function rounds or tidies an answer first.** Say so in the table's `note`, which is printed
  under it.
- **An answer is a code, such as `not_applicable`.** Give the enum a `label` property, and the table
  shows that instead. The choices in Django's `TextChoices` already have one.
- **There are several results.** See the next section.
- **The same question is in several tables.** Name it once:
  `type IsMember = Annotated[bool, Question("Is the customer a member?")]`.
- **The table grows very large.** Every combination is tried, so ten yes-or-no questions make 1,024
  cases. A table that size is hard to read too: split it.

## Comparing two amounts

A rule can only compare an answer with a fixed value, so it cannot say "the price is more than the
budget". Ask what would be left instead, and compare that with 0:

```python
from decimal import Decimal
from enum import Enum


class Purchase(Enum):
    BUY = "buy"
    ASK = "ask_first"

    @property
    def label(self) -> str:
        return {"buy": "Buy it", "ask_first": "Ask the head librarian"}[self.value]


@dataclass(frozen=True)
class NewBook:
    left: Annotated[Decimal, Question("How much of the budget is left after this book?")]


def decide_purchase(book: NewBook) -> Purchase:
    return Purchase.BUY if book.left >= 0 else Purchase.ASK


PURCHASE = DecisionTable(
    title="May we buy this book?",
    case=NewBook,
    rules=(
        Rule({"left": at_least(0)}, Purchase.BUY),
        Rule({"left": less_than(0)}, Purchase.ASK),
    ),
    note="The price includes delivery.",
)

assert_describes(PURCHASE, decide_purchase)
print(to_markdown(PURCHASE))
```

**May we buy this book?**

| U | How much of the budget is left after this book? | Answer |
| --- | --- | --- |
| 1 | at least 0 | Buy it |
| 2 | less than 0 | Ask the head librarian |

The price includes delivery.

A yes-or-no question, "Is it over the budget?", also works, but it hides the comparison from the
test. With the amount left, the test tries a cent on each side of 0, so it notices a function that
lets a book go slightly over. The subtraction itself happens where you find the facts, and needs a
test there.

## Several results from one rule

Let the function return a frozen dataclass, and give each rule one of those:

```python
from decision_tables import HitPolicy


@dataclass(frozen=True)
class Answer:
    allowed: bool
    ask_for_deposit: bool


BORROW_OR_DEPOSIT = DecisionTable(
    title="May they borrow, and do we ask for a deposit?",
    case=Request,
    hit_policy=HitPolicy.FIRST,
    rules=(
        Rule({"books": at_least(6)}, Answer(allowed=False, ask_for_deposit=False)),
        Rule({"days": less_than(30)}, Answer(allowed=True, ask_for_deposit=True)),
        Rule({}, Answer(allowed=True, ask_for_deposit=False)),
    ),
)

print(to_markdown(BORROW_OR_DEPOSIT))
```

**May they borrow, and do we ask for a deposit?**

| F | How many books do they have? | How many days since they joined? | Allowed | Ask for deposit |
| --- | --- | --- | --- | --- |
| 1 | at least 6 | - | No | No |
| 2 | - | less than 30 | Yes | Yes |
| 3 | - | - | Yes | No |

The new headings come from the field names. This table also uses the `F` hit policy, so rule 2 only
decides when rule 1 does not match.
