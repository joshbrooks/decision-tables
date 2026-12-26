"""Typed decision tables, checked against the code they describe."""

from decision_tables.markdown import to_markdown
from decision_tables.table import (
    Case,
    DecisionTable,
    Disagreement,
    HitPolicy,
    Input,
    NoRuleMatches,
    Problem,
    ProblemKind,
    Rule,
    SeveralRulesMatch,
)

__all__ = [
    "Case",
    "DecisionTable",
    "Disagreement",
    "HitPolicy",
    "Input",
    "NoRuleMatches",
    "Problem",
    "ProblemKind",
    "Rule",
    "SeveralRulesMatch",
    "to_markdown",
]
