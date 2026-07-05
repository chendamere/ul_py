"""
Shared `Rule` record used by axioms.py, definitions.py, and theorems.py -
the real axiom/definition/theorem set (converted from the original project's
axioms.ts / definitions.ts / theorems.ts), as opposed to smoke_test.py's
made-up rules.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import List, Tuple

from .ir import ParseError, parse


@dataclass(frozen=True)
class Rule:
    id: str
    name: str
    type: str  # 'axiom' | 'definition' | 'theorem'
    category: str
    description: str
    left: str
    right: str
    section: str = ""
    subsection: str = ""

    def parses(self) -> bool:
        """Whether both sides parse under ir.py's current grammar. Some source
        rules use constructs the parser doesn't model yet (see README:
        \\Tc's sequence-variable semantics, and a handful of others found
        while converting this set - flag-object chaining, braced multi-digit
        subscripts, '&'-prefixed functions, bare proposition tokens)."""
        try:
            parse(self.left)
            parse(self.right)
            return True
        except ParseError:
            return False


def patterns(rules: List[Rule]) -> List[Tuple[str, str]]:
    """(left, right) pairs for the rules usable as-is with Prover.add_rules().
    Rules that don't parse under the current grammar are silently excluded;
    use unparseable(rules) to see what was left out and why."""
    return [(r.left, r.right) for r in rules if r.parses()]


def unparseable(rules: List[Rule]) -> List[Tuple[Rule, str]]:
    """(rule, error message) for every rule excluded by patterns()."""
    out = []
    for r in rules:
        try:
            parse(r.left)
            parse(r.right)
        except ParseError as e:
            out.append((r, str(e)))
    return out
