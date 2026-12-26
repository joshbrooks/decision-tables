# Glossary

| Word | Meaning | In the code |
| --- | --- | --- |
| **Case** | One complete set of answers, such as one parcel | your dataclass |
| **Question** | What a column asks. DMN calls it an *input* | `Question` |
| **Condition** | What a rule asks of one answer: a value, a range, or one of several | `at_most(5)` |
| **Rule** | One row: its conditions, and the output if they all hold | `Rule` |
| **Output** | What the table decides | the second part of a `Rule` |
| **Hit policy** | What happens when several rules match | `HitPolicy` |
| **Unique (U)** | Only one rule may match. This is the default | `HitPolicy.UNIQUE` |
| **First (F)** | The first matching rule, from the top, decides | `HitPolicy.FIRST` |
| **Gap** | A case that no rule matches | `ProblemKind.GAP` |
| **Overlap** | A case that several rules match, when only one may | `ProblemKind.OVERLAP` |
| **Unreachable** | A rule that never decides, because earlier rules always do | `ProblemKind.UNREACHABLE` |

## What DMN has that this library does not

[DMN](https://www.omg.org/spec/DMN) (Decision Model and Notation) is a standard kept by the Object
Management Group. This library borrows its table layout and words. It does not have:

- FEEL, the standard's expression language: conditions are Python values;
- DMN files: tables cannot be read from them or written to them;
- the other hit policies: Any, Priority, Collect, Rule order and Output order;
- diagrams that connect several decisions.
