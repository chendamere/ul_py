"""
Prover: the public API. Wraps one persistent egglog EGraph.

    p = Prover()
    p.add_rule(",i \\Od m, j \\Od n,", ",j \\Od n, i \\Od m,")
    p.add_rules(my_rule_list)                 # [(left, right), ...]
    p.check_equivalent(target_left, target_right)   # -> bool

Rules accumulate on one EGraph, so later checks benefit from structure/work shared
with earlier ones - this is the normal, idiomatic way to use an e-graph, not a shortcut.

`max_iterations` bounds the equality-saturation run. True saturation (run until no
rule fires) is not the default: a rule set with swap-style axioms (A,B <=> B,A) is not
confluent and can blow up the e-graph well before any real fixpoint, the same failure
mode noted in the egglog project's own writeups on AC rules. Raise the bound for
harder proofs; a failed check does not necessarily mean "false", only "not found in
this many rounds" - see README.
"""

from __future__ import annotations

from typing import Iterable, Tuple

from egglog import EGraph, EggSmolError, eq

from .terms import ground_term, rule_terms

try:
    from egglog import birewrite
except ImportError:  # pragma: no cover - defensive, egglog always has this
    raise


class Prover:
    def __init__(self) -> None:
        self._egraph = EGraph()
        self._rule_count = 0
        self._check_count = 0

    def add_rule(self, left: str, right: str) -> None:
        """Register one axiom/theorem, usable in either direction (matches the
        source system, where every stated equivalence can be applied L->R or R->L)."""
        lhs, rhs = rule_terms(left, right)
        self._egraph.register(birewrite(lhs).to(rhs))
        self._rule_count += 1

    def add_rules(self, rules: Iterable[Tuple[str, str]]) -> None:
        for left, right in rules:
            self.add_rule(left, right)

    @property
    def rule_count(self) -> int:
        return self._rule_count

    def check_equivalent(self, left: str, right: str, max_iterations: int = 8) -> bool:
        """Is `left <=> right` reachable from the registered rules? Runs equality
        saturation for up to `max_iterations` rounds, then checks whether the two
        expressions ended up in the same equivalence class."""
        self._check_count += 1
        a = self._egraph.let(f"_check_{self._check_count}_a", ground_term(left))
        b = self._egraph.let(f"_check_{self._check_count}_b", ground_term(right))
        self._egraph.run(max_iterations)
        try:
            self._egraph.check(eq(a).to(b))
            return True
        except EggSmolError:
            return False
