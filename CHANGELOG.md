# Changelog

## 0.1.0 (not released)

- Decision tables whose questions are the fields of a dataclass, checked by your type checker.
- Yes-or-no questions, choices, whole numbers, decimals, dates and blanks, with ranges.
- `problems` finds gaps, overlaps and rules that never decide.
- `disagreements` and `assert_describes` compare a table with a function.
- `to_markdown` writes the table for people to read, with an optional note under it. An enum with a
  `label` is shown by that label.
