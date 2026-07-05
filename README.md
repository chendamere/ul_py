# ul_prover

A minimized, from-scratch rebuild of the proof-step verification core, in Python,
built on [egglog](https://github.com/egraphs-good/egglog-python) (equality
saturation / e-graphs) instead of the original VF2 subgraph-matching approach.

Scope, as agreed: **parsing + "is A ⟺ B provable from these rules" only.** No
multi-step proof chains, no book-order rule citation, no expression reconstruction,
and no bundled axiom set - you supply the rules.

## Quick start

```python
from ul_prover import Prover

p = Prover()
p.add_rule(",i \\Od m, j \\Oc n,", ",j \\Oc n, i \\Od m,")   # an axiom, both directions
p.add_rules(my_axiom_list)                                    # [(left, right), ...]

p.check_equivalent(", a \\Od b, c \\Oc d,", ", c \\Oc d, a \\Od b,")  # -> True
```

Run `python -m ul_prover.smoke_test` for a few worked examples, including one
straight from the original project's own `SubstitutionExample.tsx` (the
ID-Branch-Distribution axiom).

## File map

| File | Contents |
|---|---|
| `ir.py` | Parser: expression string → `App` / `Step` / `Branch` (plain dataclasses, no egglog dependency - reusable if you ever want to feed an AI model this IR directly instead of raw text) |
| `terms.py` | egglog schema (`Operand`, `OpApp`, `Node`) + IR→term conversion + rule-pattern construction |
| `prover.py` | `Prover`: the public API, one persistent `EGraph` |
| `smoke_test.py` | Synthetic sanity tests (not the real axiom set) |

## Design decisions

**Branches are ordinary terms, not a cond-node/tail-node DAG.** The original
represented `\Bb{cond}{top}{bottom}` as a condition node and a separate tail node,
joined by typed edges (0-4), with "do these two arms converge" answered by a
reachability search - reimplemented independently in three different files
(`DAGGraphVisual.tsx`, `dagToExpr.ts`, `DAGInjection.ts`'s head/tail counting).
Here, a branch is just `Node.branch(kind, cond, top, bottom, rest)` - one term
constructor. Convergence is just "the two arms' `rest` is the same term," which
congruence closure (a primitive of e-graphs) gives you for free. `Bb`, `Blb`,
`Brb`, `Brs` all reuse this one shape; only the `kind` string tag (and an
empty-condition sentinel for `Brb`/`Brs`) distinguishes them, matching the source
grammar's four spellings without four code paths.

**Fixed-arity operator nodes (`a0`/`a1`/`a2`/`a3`), not a variable-length list.**
The natural first instinct is `operands: Vec[Operand]` for any arity. That doesn't
work: egglog's container types (`Vec`/`Map`/`Set`) don't support e-matching pattern
variables placed inside them - a rewrite rule built that way fails at runtime with
`Variable ... is ungrounded` (verified directly against egglog 13.2 while building
this). Every operator in the grammar has 0-3 operands (only `\+` and `\times` use
3), so four fixed-arity constructors cover the whole language and actually work
with rewriting.

**Rules get one shared trailing pattern variable automatically.** The original
system's "Equivalent Substitution: `M·A·N ⟺ M·B·N`" was a distinct, explicitly
coded inference rule (in `rules.ts`) - matching `A ⟺ B` embedded anywhere inside a
larger target had to be engineered on purpose. Here, both sides of every rule you
add get one shared `rest`-of-expression variable appended automatically, so the
rule matches wherever its stated pattern occurs, not only when it's the whole
expression - this is just what term-rewriting inherently does, so the
`M·A·N ⟺ M·B·N` case needed no special code (checked directly - see
`test_rule_fires_in_context` in the smoke tests). Likewise, matching *before* the
pattern needs nothing special either - the pattern is found as a subterm at any
depth automatically.

**Rule operands are universal variables; target operands are ground constants.**
Both share the same parser and the same `Operand` term type - `terms.py` decides
which is which per call: `rule_terms()` turns every distinct operand name into an
egglog pattern variable (correctly enforcing "same letter twice ⇒ same binding,"
which was custom bookkeeping in the old matcher's `varToTarget`/`targetToVar`
maps); `ground_term()` turns every operand name into a plain constant.

## What's intentionally out of scope right now

- **`\Tc` (arbitrary sub-chain wildcard).** It parses (as an ordinary 1-operand
  application) but its real semantics - "matches any sub-sequence of operations,"
  a sequence variable - aren't modeled. Standard e-matching only binds single
  subterms, not variable-length runs of siblings; supporting this properly needs
  either a dedicated sequence-variable extension or pre-expanding `\Tc` patterns
  to bounded lengths before handing them to egglog. Worth its own conversation
  once the rest is validated against your real axiom set.
- **The `\Oe`/`\Pu` "definedness" compatibility hack.** The old matcher had a
  special case letting a pattern's `\Oe` (equals) match a target's `\Pu` (defined)
  node - and we found a real bug in it (it silently dropped the constraint on the
  second operand). That behavior isn't carried over here. If you still want it,
  it should be expressed as an ordinary rule your rule set supplies, not a hidden
  operator-compatibility special case baked into the engine - keeping the engine
  itself free of hand-coded operator semantics is part of the point of moving to
  a general rewriting engine.
- **Grammar/operand-instantiation checking** (can't reinstantiate without
  releasing). Note this was already a no-op in the current codebase
  (`grammarChecker.ts` always returns valid) - not a regression, just not
  reintroduced here either.
- Multi-step proof chains, book-order rule citation, and expression
  reconstruction/extraction, per the agreed scope for this round.

## On the performance problem this was meant to solve

Equality saturation doesn't make the underlying problem easy - it changes its
shape. `Prover.check_equivalent(..., max_iterations=8)` bounds the search
explicitly rather than running to a true fixpoint, on purpose: a rule set with
unrestricted swap-style axioms (`A,B ⟺ B,A`) is not confluent, and letting it run
to genuine saturation can blow up the e-graph well before reaching one - the exact
same failure mode the egglog project documents for associativity/commutativity
rules on ordinary arithmetic. Treat `max_iterations` as a dial: a `False` result
means "not found within this many rounds," not a proof of falsehood. Once this is
tested against your real axiom set, the next useful step is almost certainly a
`Schedule` that runs cheap/structural rules to saturation first and defers the
expensive swap-style ones - egglog supports this natively (see `run()` +
`Schedule` composition in its docs) and is the direct analogue of the
term-indexing suggestions from before.

## Where AI integration plugs in later

- The `App`/`Step`/`Branch` IR in `ir.py` has no egglog dependency - it's a clean
  target for a model to read or generate directly (e.g., proposing a candidate
  intermediate lemma as IR, which you'd then verify for real via `Prover`).
- Once extraction is in scope, egglog's cost-model hooks are exactly where a
  learned cost function (e.g., a small model scoring "how close is this term to
  the goal") would plug in, instead of a fixed structural cost.
- Rule *selection/ranking* (which of possibly many supplied axioms to register or
  prioritize for a given target) is a natural place for a learned ranker, same
  idea as the success-rate heuristic already in the original `ruleStatistics.ts`,
  just upgraded from a hand-written score to a learned one.
