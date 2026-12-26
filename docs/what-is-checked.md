# What is checked

| Function | Says | Exact? |
| --- | --- | --- |
| `problems(table)` | Which cases have no answer or several, and which rules never decide | Yes |
| `disagreements(table, function)` | Where the function gives another answer than the table | Not for numbers and dates |
| `assert_describes(table, function)` | Fails if either of these finds anything | As above |

## Why `problems` is exact

There are endless weights between 0 and 5 kg, so it cannot try them all. It does not need to. If the
only limit in your rules is 5, then every weight below 5 meets the same conditions. One of them
stands for all.

The limits in your rules cut the numbers into pieces: each limit, and each stretch before, between
and after them. `problems` tries one value from every piece, in every combination with the other questions.
It knows that nothing lies between the whole numbers 4 and 5, and that 4.5 does when the type is
`Decimal`.

## Why `disagreements` can miss something

Your function can have a limit that the table does not mention. For yes-or-no questions and choices,
every combination is tried, so nothing is missed. For numbers and dates it tries:

- each limit in the table's rules, and in `within`;
- the values right beside each limit: the next whole number or day, or for `Decimal` a hundredth of
  the last digit used (0.01 beside 5, and 0.001 beside 2.5);
- the middle between two limits, and one step of 1 beyond the first and last.

If no rule mentions a question and it has no `within`, there are no limits, and it tries one value.
So a function that uses the weight can agree with a table that forgot to ask about it.

So it finds a limit that is wrong, but it can miss a special case:

```python
from dataclasses import dataclass
from typing import Annotated

from decision_tables import DecisionTable, Question, Rule, at_least, at_most, disagreements


@dataclass(frozen=True)
class Order:
    items: Annotated[int, Question("How many items?")]


discount = DecisionTable(
    "Discount", Order, (Rule({"items": at_most(9)}, 0), Rule({"items": at_least(10)}, 5))
)


def with_a_secret(order: Order) -> int:
    if order.items == 777:
        return 100
    return 5 if order.items >= 10 else 0


print(disagreements(discount, with_a_secret))
```

```text
[]
```

If you know of such a value, give it a rule of its own, and take it out of the range it was in. Then
it is tried.

## Every combination must be possible

The checks make a case from every combination of answers. If your dataclass refuses some of them, for
example because an end date is before its start, the checks stop with its error. Ask a question that
rules the combination out instead, such as "Does it end before it starts?".

## What nothing here checks

- **That the rule is right.** The table and the function can agree and both be wrong.
- **How the facts are found.** Only the decision is compared.
- **The words.** Nobody but a reader can tell whether a question describes its field.
