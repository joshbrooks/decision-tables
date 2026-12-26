# decision-tables

Write a business rule as a table people can read, and prove it matches the code that decides.

A decision table lists the questions a rule asks and the answer for each combination. The layout and
words come from [DMN](https://www.omg.org/spec/DMN), the standard for decision tables. This is an
early version: tables are written in Python, and every input lists all the values it can take.

```python
from decision_tables import DecisionTable, Input, Rule, to_markdown

table = DecisionTable(
    title="Delivery charge",
    inputs=(
        Input("member", "Is the customer a member?"),  # Yes or No unless you list other values
        Input("weight", "How heavy is the parcel?", ("Up to 5 kg", "More than 5 kg")),
    ),
    rules=(
        Rule({"weight": "More than 5 kg"}, "Extra"),  # membership does not matter
        Rule({"member": True, "weight": "Up to 5 kg"}, "Free"),
        Rule({"member": False, "weight": "Up to 5 kg"}, "Standard"),
    ),
)

table.decide(member=True, weight="Up to 5 kg")  # "Free"
table.problems()  # [] : no gaps, no overlaps, no rule that never decides
print(to_markdown(table))
```

| U | Is the customer a member? | How heavy is the parcel? | Answer |
| --- | --- | --- | --- |
| 1 | - | More than 5 kg | Extra |
| 2 | Yes | Up to 5 kg | Free |
| 3 | No | Up to 5 kg | Standard |

## Describe code you already have

Keep the function that decides, and put a table beside it. One test then runs the function for every
combination, so the two cannot drift apart:

```python
def test_the_table_matches_the_code():
    assert table.problems() == []
    assert table.disagreements(delivery_charge) == []
```

`delivery_charge` takes the inputs as keyword arguments.

## Not here yet

Number and date ranges, several outputs, hit policies other than Unique and First, FEEL expressions,
and reading or writing DMN files.
