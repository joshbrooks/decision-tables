# Tutorial: a table for library loans

A library decides how long someone may keep a book. In about ten minutes you will write that rule as
a table, let the library find what you forgot, and compare the table with a function.

## 1. Ask the questions

Each field of a frozen dataclass is one question. Its type says which answers are possible.

```python
from dataclasses import dataclass
from typing import Annotated, Literal

from decision_tables import (
    DecisionTable,
    Question,
    Rule,
    assert_describes,
    at_least,
    between,
    problems,
    to_markdown,
)


@dataclass(frozen=True)
class Loan:
    reader: Annotated[Literal["adult", "child"], Question("Who is borrowing?")]
    overdue: Annotated[int, Question("How many books are overdue?", within=at_least(0))]
```

`within` says that nobody has fewer than 0 books overdue, so no rule has to cover it.

| For | Use the type | A rule can ask for |
| --- | --- | --- |
| Yes or no | `bool` | `True`, `False` |
| One of a list | an `Enum`, or `Literal["a", "b"]` | a value, or `one_of(...)` |
| A whole number | `int` | a number, a range, or `one_of(...)` |
| Any number | `Decimal` | a number, a range, or `one_of(...)` |
| A day | `date` | a day, a range, or `one_of(...)` |
| An answer that can be blank | any of these with `\| None` | also `None` |

The ranges are `less_than`, `at_most`, `more_than`, `at_least` and `between`. `between(1, 3)`
includes both ends; `between(1, 3, includes_low=False)` leaves out the 1.

`one_of` takes values, ranges and `None`, in any mix. For a date that can be blank,
`one_of(None, less_than(date(2030, 3, 1)))` means "blank, or before 1 March 2030".

## 2. Write the rules, and find the gap

The answer here is a number of days. It could also be text, an `Enum`, or a dataclass with several
parts. If some rules answer `None`, give the table a type so your type checker accepts the mix:
`loans: DecisionTable[Loan, int | None] = ...`.

```python
loans = DecisionTable(
    title="Days a book may be kept",
    case=Loan,
    rules=(
        Rule({"reader": "adult", "overdue": 0}, 21),
        Rule({"reader": "child", "overdue": 0}, 28),
        Rule({"overdue": between(1, 3)}, 7),
    ),
)

for problem in problems(loans):
    print(problem)
```

```text
no rule matches Loan(reader='adult', overdue=4)
no rule matches Loan(reader='child', overdue=4)
```

Nobody said what happens to a reader with more than three books overdue. The table is incomplete,
and `decide` would raise `NoRuleMatches` for them.

## 3. Fill the gap

```python
LOANS = DecisionTable(
    title="Days a book may be kept",
    case=Loan,
    rules=(
        Rule({"reader": "adult", "overdue": 0}, 21),
        Rule({"reader": "child", "overdue": 0}, 28),
        Rule({"overdue": between(1, 3)}, 7),
        Rule({"overdue": at_least(4)}, 0),
    ),
)

assert problems(LOANS) == []
print(to_markdown(LOANS))
```

**Days a book may be kept**

| U | Who is borrowing? | How many books are overdue? | Answer |
| --- | --- | --- | --- |
| 1 | adult | 0 | 21 |
| 2 | child | 0 | 28 |
| 3 | - | 1 to 3 | 7 |
| 4 | - | at least 4 | 0 |

The `U` means that only one rule may match. If two could, `problems` reports the overlap.

## 4. Compare it with a function

Suppose the library's software already decides this, in Python:

```python
def days_allowed(loan: Loan) -> int:
    if loan.overdue > 4:
        return 0
    if loan.overdue > 0:
        return 7
    return 28 if loan.reader == "child" else 21


try:
    assert_describes(LOANS, days_allowed)
except AssertionError as error:
    print(error)
```

```text
'Days a book may be kept' does not describe days_allowed:
  Loan(reader='adult', overdue=4): rule 4 says 0, the function says 7
  Loan(reader='child', overdue=4): rule 4 says 0, the function says 7
```

The table says 4 overdue books are too many, and the function allows them. The library cannot know
which is right. It tells you where to ask.

## Next

In your own project, `assert_describes` goes in a test:
[Describe code you already have](describe-existing-code.md).
