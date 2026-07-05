"""
Verifies real, hand-written proofs (parsed from .tex chapters via tex_proofs.py)
step by step, instead of only asking "is left <=> right reachable within N
iterations of blind search" (which is what theorems.py's runner does for the
bundled theorems.ts corpus, and finds only ~3% of it).

Each proof line is fully ground (concrete operand names, not universal
patterns), so verifying one step is exactly Prover.check_equivalent(line_k,
line_k+1) with a small iteration bound - if the step is really a single rule
application, saturation should find it almost immediately.

One category of step can't go through check_equivalent at all: the "axioms of
creativity" (create-id, create-copy, ...) and thm-add-general are excluded
from base_rules.RULESET because their left side is empty - egglog refuses to
register "insert this anywhere" as an abstract rewrite (see README). But a
concrete proof step using one is just "insert/remove this exact ground
subsequence at this exact position", which doesn't need a registered rule at
all - it's checked structurally in Python against the known creation shapes.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional, Tuple

from .axioms import AXIOMS
from .base_rules import new_prover
from .ir import Item, ParseError, parse
from .rules import Rule
from .tex_proofs import ProvenTheorem

# The 9 axioms with a completely empty left side ("axioms of creativity" +
# thm-add-general) - unregistrable as abstract rules (base_rules.EXCLUDED),
# but checkable structurally once both sides of a step are ground.
_CREATION_IDS = {
    "create-branch", "create-copy", "create-id", "create-subnode",
    "create-global", "create-temp", "create-next-prev", "create-empty",
    "thm-add-general",
}
_CREATION_RULES = [r for r in AXIOMS if r.id in _CREATION_IDS]


def _item_signature(items: Tuple[Item, ...]) -> List[tuple]:
    """A structural signature of an item sequence: for each item, its "shape"
    (op/kind + which operand slots must be equal to which other slots), with
    concrete operand names abstracted away. Two ground sequences with the same
    signature are the same up to fresh operand-naming."""
    sig = []
    seen: dict = {}

    def slot(name: str) -> int:
        return seen.setdefault(name, len(seen))

    for it in items:
        if hasattr(it, "app"):  # Step
            sig.append(("step", it.app.op, tuple(slot(n) for n in it.app.operands)))
        else:  # Branch
            cond = (it.cond.op, tuple(slot(n) for n in it.cond.operands)) if it.cond else None
            sig.append(("branch", it.kind, cond, _item_signature(it.top), _item_signature(it.bottom)))
    return sig


_CREATION_SIGNATURES = [(r.id, _item_signature(parse(r.right))) for r in _CREATION_RULES]


def _is_creation_step(a_items: Tuple[Item, ...], b_items: Tuple[Item, ...]) -> Optional[str]:
    """Is b_items == a_items with exactly one creation-axiom instance inserted
    (or removed, checked by swapping args) at some contiguous position?
    Returns the matching axiom id, or None."""
    if len(b_items) <= len(a_items):
        return None
    diff = len(b_items) - len(a_items)
    for pos in range(len(a_items) + 1):
        if b_items[:pos] != a_items[:pos]:
            continue
        if b_items[pos + diff:] != a_items[pos:]:
            continue
        candidate = b_items[pos:pos + diff]
        candidate_sig = _item_signature(candidate)
        for rule_id, shape in _CREATION_SIGNATURES:
            if candidate_sig == shape:
                return rule_id
    return None


@dataclass
class StepResult:
    left: str
    right: str
    ok: bool
    via: str  # "rewrite" | "creation:<id>" | "not found"


@dataclass
class ProofReport:
    theorem: ProvenTheorem
    overall_ok: bool
    steps: List[StepResult]

    @property
    def fully_verified(self) -> bool:
        return self.overall_ok and all(s.ok for s in self.steps)


def verify_step(left: str, right: str, max_iterations: int = 4) -> StepResult:
    p = new_prover()
    if p.check_equivalent(left, right, max_iterations=max_iterations):
        return StepResult(left, right, True, "rewrite")

    try:
        left_items, right_items = parse(left), parse(right)
    except ParseError:
        return StepResult(left, right, False, "not found")

    rule_id = _is_creation_step(left_items, right_items) or _is_creation_step(right_items, left_items)
    if rule_id:
        return StepResult(left, right, True, f"creation:{rule_id}")
    return StepResult(left, right, False, "not found")


def verify_theorem(theorem: ProvenTheorem, max_iterations: int = 4) -> ProofReport:
    p = new_prover()
    overall_ok = p.check_equivalent(theorem.left, theorem.right, max_iterations=max_iterations)

    steps: List[StepResult] = []
    for a, b in zip(theorem.steps, theorem.steps[1:]):
        steps.append(verify_step(a, b, max_iterations=max_iterations))

    return ProofReport(theorem=theorem, overall_ok=overall_ok, steps=steps)


def verify_all(theorems: List[ProvenTheorem], max_iterations: int = 4) -> List[ProofReport]:
    return [verify_theorem(t, max_iterations=max_iterations) for t in theorems]


def print_report(reports: List[ProofReport]) -> None:
    with_proof = [r for r in reports if r.theorem.steps]
    without_proof = [r for r in reports if not r.theorem.steps]

    step_total = sum(len(r.steps) for r in with_proof)
    step_ok = sum(sum(1 for s in r.steps if s.ok) for r in with_proof)
    fully_ok = sum(1 for r in with_proof if r.fully_verified)
    stated_ok = sum(1 for r in without_proof if r.overall_ok)

    print(f"{len(with_proof)} theorems with a proof: {fully_ok} fully step-verified, "
          f"{step_ok}/{step_total} individual steps verified")
    print(f"{len(without_proof)} theorems with no proof given: {stated_ok} verified directly "
          f"(left <=> right, no intermediate steps to check)")

    for r in with_proof:
        if r.fully_verified:
            continue
        print(f"\n{r.theorem.name}")
        print(f"  overall left<=>right: {'OK' if r.overall_ok else 'not found'}")
        for i, s in enumerate(r.steps):
            if not s.ok:
                print(f"  step {i}: FAILED  {s.left}  -->  {s.right}")

    for r in without_proof:
        if not r.overall_ok:
            print(f"\n{r.theorem.name}: stated left<=>right NOT verified directly "
                  f"({r.theorem.left}  <=>  {r.theorem.right})")
