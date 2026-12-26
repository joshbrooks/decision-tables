"""Typed decision tables, checked against the code they describe."""

from decision_tables.checks import (
    Disagreement,
    Problem,
    ProblemKind,
    assert_describes,
    disagreements,
    problems,
)
from decision_tables.conditions import (
    OneOf,
    Range,
    at_least,
    at_most,
    between,
    less_than,
    more_than,
    one_of,
)
from decision_tables.markdown import to_markdown
from decision_tables.questions import Question
from decision_tables.table import (
    DecisionTable,
    HitPolicy,
    NoRuleMatches,
    Rule,
    SeveralRulesMatch,
)

__all__ = [
    "DecisionTable",
    "Disagreement",
    "HitPolicy",
    "NoRuleMatches",
    "OneOf",
    "Problem",
    "ProblemKind",
    "Question",
    "Range",
    "Rule",
    "SeveralRulesMatch",
    "assert_describes",
    "at_least",
    "at_most",
    "between",
    "disagreements",
    "less_than",
    "more_than",
    "one_of",
    "problems",
    "to_markdown",
]
