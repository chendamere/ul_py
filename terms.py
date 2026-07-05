"""
Egglog term schema for Universal Language expressions, and IR -> term conversion.

Design notes (see README for the full rationale):

* Branches are ordinary terms, not a cond-node/tail-node pair joined by typed edges.
  `Node.branch(kind, cond, top, bottom, rest)` carries its own continuation ("rest")
  directly, so convergence of the two arms is just structural equality of `rest`,
  handled for free by e-graph congruence closure. Bb, Blb, Brb, Brs all use this same
  shape; only the `kind` tag (and an empty-cond sentinel for Brb/Brs) distinguishes them,
  so the four original branch DAG-building code paths collapse into one.

* Operator arity is fixed at 0-3 operands (a0/a1/a2/a3), covering every operator in the
  grammar (only `\\+` and `\\times` ever use 3). A `Vec[Operand]`-style variable-arity
  container was tried first and rejected: egglog's container types don't e-match pattern
  variables inside them ("Variable ... is ungrounded") - fixed-arity constructors are
  both simpler and the only approach that actually works with rewrite rules.

* A rule's two sides share one trailing pattern variable ("the rest of the expression").
  This reproduces the original "Equivalent Substitution: M.A.N <=> M.B.N" behavior
  automatically, since egglog rewrites a pattern wherever it occurs as a subterm - no
  separate substitution-in-context inference rule is needed (verified in dev testing).
"""

from __future__ import annotations

from typing import Dict, Iterable, List, Sequence, Tuple

from egglog import Expr, StringLike, var, vars_

from .ir import App as IRApp
from .ir import Branch, Item, Step, parse


class Operand(Expr):
    """A leaf operand. Concrete name for ground/target expressions, or an egglog
    pattern-variable slot for rule sides (rule operands are universally quantified,
    matching the source language's semantics - see Grammar.tsx / OperandNormalizer)."""

    def __init__(self, name: StringLike) -> None: ...


class OpApp(Expr):
    """One operator application (no chaining). Reused both for chain steps and for
    branch conditions, since a condition is just an application too."""

    @classmethod
    def a0(cls, op: StringLike) -> "OpApp": ...
    @classmethod
    def a1(cls, op: StringLike, o1: Operand) -> "OpApp": ...
    @classmethod
    def a2(cls, op: StringLike, o1: Operand, o2: Operand) -> "OpApp": ...
    @classmethod
    def a3(cls, op: StringLike, o1: Operand, o2: Operand, o3: Operand) -> "OpApp": ...


_NO_COND = OpApp.a0("_none")  # sentinel condition for Brb/Brs (which have none)


class Node(Expr):
    """A chain of operations and/or branches."""

    @classmethod
    def end(cls) -> "Node": ...
    @classmethod
    def step(cls, op: OpApp, rest: "Node") -> "Node": ...
    @classmethod
    def branch(cls, kind: StringLike, cond: OpApp, top: "Node", bottom: "Node", rest: "Node") -> "Node": ...


def _build_app(app: IRApp, env: Dict[str, Operand]) -> OpApp:
    operands = [env.get(name, Operand(name)) for name in app.operands]
    if len(operands) == 0:
        return OpApp.a0(app.op)
    if len(operands) == 1:
        return OpApp.a1(app.op, operands[0])
    if len(operands) == 2:
        return OpApp.a2(app.op, operands[0], operands[1])
    if len(operands) == 3:
        return OpApp.a3(app.op, operands[0], operands[1], operands[2])
    raise ValueError(f"Operator {app.op!r} has {len(operands)} operands; only 0-3 are supported")


def _build_chain(items: Sequence[Item], env: Dict[str, Operand], tail: Node) -> Node:
    if not items:
        return tail
    head, rest_items = items[0], items[1:]
    rest_term = _build_chain(rest_items, env, tail)
    if isinstance(head, Step):
        return Node.step(_build_app(head.app, env), rest_term)
    assert isinstance(head, Branch)
    top_term = _build_chain(head.top, env, Node.end())  # arms are self-contained
    bottom_term = _build_chain(head.bottom, env, Node.end())
    cond_term = _build_app(head.cond, env) if head.cond is not None else _NO_COND
    return Node.branch(head.kind, cond_term, top_term, bottom_term, rest_term)


def collect_operand_names(items: Iterable[Item]) -> List[str]:
    """Distinct operand names appearing anywhere in an item list, first-seen order."""
    seen: Dict[str, None] = {}

    def visit(items: Iterable[Item]) -> None:
        for it in items:
            if isinstance(it, Step):
                for name in it.app.operands:
                    seen.setdefault(name, None)
            else:
                if it.cond is not None:
                    for name in it.cond.operands:
                        seen.setdefault(name, None)
                visit(it.top)
                visit(it.bottom)

    visit(items)
    return list(seen.keys())


def ground_term(expr: str) -> Node:
    """Parse a concrete (variable-free) expression into an egglog term."""
    return _build_chain(parse(expr), {}, Node.end())


def rule_terms(left: str, right: str) -> Tuple[Node, Node]:
    """
    Parse a rule's two sides into a pair of egglog terms suitable for rewrite()/birewrite().
    Every distinct operand name in the rule becomes a fresh universally-quantified
    pattern variable, and both sides share one trailing "rest" variable so the rule
    matches its stated pattern wherever it occurs, not only when it is the whole expression.
    """
    left_items = parse(left)
    right_items = parse(right)
    names = collect_operand_names(left_items)
    names += [n for n in collect_operand_names(right_items) if n not in names]

    env: Dict[str, Operand] = {}
    if names:
        for name, v in zip(names, vars_(" ".join(names), Operand)):
            env[name] = v

    rest = var("_rest", Node)
    lhs = _build_chain(left_items, env, rest)
    rhs = _build_chain(right_items, env, rest)
    return lhs, rhs
