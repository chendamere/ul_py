"""
Smoke tests only. These are made-up rules for exercising the pipeline (parser ->
egglog terms -> equality saturation -> check), not the project's real axioms -
supply those separately via Prover.add_rules(...).

Run: python -m ul_prover.smoke_test
"""

from __future__ import annotations

from .ir import parse
from .prover import Prover


def test_parser_roundtrip_shapes() -> None:
    items = parse(", i \\Od m, j \\Oc n,")
    assert len(items) == 2
    assert items[0].app.op == "\\Od" and items[0].app.operands == ("i", "m")
    assert items[1].app.op == "\\Oc" and items[1].app.operands == ("j", "n")

    items = parse(", a+b:c,")
    assert items[0].app.op == "\\+" and items[0].app.operands == ("a", "b", "c")

    items = parse(", Rc(m;n),")
    assert items[0].app.op == "Rc" and items[0].app.operands == ("m", "n")

    items = parse(", \\Or,")
    assert items[0].app.op == "\\Or" and items[0].app.operands == ()

    items = parse(", \\Bb{i \\Oe j}{,a \\Od b,}{,},")
    branch = items[0]
    assert branch.kind == "Bb"
    assert branch.cond.op == "\\Oe" and branch.cond.operands == ("i", "j")
    assert len(branch.top) == 1 and len(branch.bottom) == 0

    items = parse(", \\Brb{,a \\Od b,}{,c \\Oc d,},")
    branch = items[0]
    assert branch.kind == "Brb" and branch.cond is None
    print("parser shape tests: OK")


def test_simple_swap_rule() -> None:
    p = Prover()
    p.add_rule(",i \\Od m, j \\Oc n,", ",j \\Oc n, i \\Od m,")
    assert p.check_equivalent(", a \\Od b, c \\Oc d,", ", c \\Oc d, a \\Od b,") is True
    assert p.check_equivalent(", a \\Od b, c \\Oc d,", ", a \\Od b, c \\Oc d,") is True
    assert p.check_equivalent(", a \\Od b, c \\Oc d,", ", c \\Oc d, a \\Od e,") is False
    print("simple swap rule: OK")


def test_rule_fires_in_context() -> None:
    """M.A.N <=> M.B.N should work without any special-casing: the rule should fire
    even when the matched pattern is not the whole expression."""
    p = Prover()
    p.add_rule(",i \\Od m, j \\Oc n,", ",j \\Oc n, i \\Od m,")
    target = ", z \\Os, a \\Od b, c \\Oc d, w \\Op,"
    expected = ", z \\Os, c \\Oc d, a \\Od b, w \\Op,"
    assert p.check_equivalent(target, expected) is True
    print("rule fires under surrounding context: OK")


def test_branching() -> None:
    """The ID-Branch Distribution shape from the original project's own example set:
    an operation before an empty \\Blb branch is equivalent to the same operation
    duplicated into both (previously empty) arms."""
    p = Prover()
    p.add_rule(
        ",i \\Od m, \\Blb{j \\Oe t}{,}{,},",
        ", \\Blb{j \\Oe t}{,i \\Od m,}{,i \\Od m,},",
    )
    target = ", a \\Od b, \\Blb{c \\Oe d}{,}{,},"
    expected = ", \\Blb{c \\Oe d}{,a \\Od b,}{,a \\Od b,},"
    assert p.check_equivalent(target, expected) is True

    wrong = ", \\Blb{c \\Oe d}{,a \\Od b,}{,x \\Od y,},"  # mismatched bottom arm
    assert p.check_equivalent(target, wrong) is False
    print("branching (Blb distribution): OK")


if __name__ == "__main__":
    test_parser_roundtrip_shapes()
    test_simple_swap_rule()
    test_rule_fires_in_context()
    test_branching()
    print("\nAll smoke tests passed.")
