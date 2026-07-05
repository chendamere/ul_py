"""
The working rule set: AXIOMS + DEFINITIONS reduced to what the current engine
can actually register with a Prover.

Two things can knock a rule out along the way:

1. Its left/right sides don't parse under ir.py's grammar (Rule.parses() /
   rules.patterns() already filter these - see rules.py).
2. It parses, but isn't a valid rewrite in either direction: a variable
   appears on only one side (an "Error absorbs X" elimination, or a
   "create a fresh node" introduction), and egglog rejects any direction
   that would need to conjure a value for it out of nothing. These are
   real axioms in the source, just not expressible as e-graph rewrites -
   the fix would be adding existential/generative support to Prover, which
   is out of scope here (see README).

RULESET is (left, right, bidirectional) triples ready for repeated
Prover.add_rule(left, right, bidirectional=bidirectional) calls. EXCLUDED is
(Rule, reason) for everything left out, for reporting.
"""

from __future__ import annotations

from typing import List, Tuple

from egglog import EggSmolError

from .axioms import AXIOMS
from .definitions import DEFINITIONS
from .prover import Prover
from .rules import Rule

_ALL: List[Rule] = list(AXIOMS) + list(DEFINITIONS)


def _classify() -> Tuple[List[Tuple[str, str, bool]], List[Tuple[Rule, str]]]:
    ruleset: List[Tuple[str, str, bool]] = []
    excluded: List[Tuple[Rule, str]] = []
    for rule in _ALL:
        if not rule.parses():
            excluded.append((rule, "does not parse under ir.py's current grammar"))
            continue
        try:
            Prover().add_rule(rule.left, rule.right, bidirectional=True)
            ruleset.append((rule.left, rule.right, True))
            continue
        except EggSmolError:
            pass
        try:
            Prover().add_rule(rule.left, rule.right, bidirectional=False)
            ruleset.append((rule.left, rule.right, False))
        except EggSmolError as e:
            excluded.append((rule, f"not expressible as a rewrite in either direction: {e}"))
    return ruleset, excluded


RULESET, EXCLUDED = _classify()


def new_prover() -> Prover:
    """A fresh Prover with every registrable axiom/definition already loaded."""
    p = Prover()
    for left, right, bidirectional in RULESET:
        p.add_rule(left, right, bidirectional=bidirectional)
    return p
