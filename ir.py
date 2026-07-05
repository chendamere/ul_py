"""
Parser for the Universal Language expression grammar.

Grammar (unchanged from the original project):
    expr       := item (',' item)*
    item       := branch | application
    branch     := ('\\Bb'|'\\Bs') '{' cond '}' '{' expr '}' '{' expr '}'   (kind 'Bb', converges)
                | ('\\Blb'|'\\Bls') '{' cond '}' '{' expr '}' '{' expr '}' (kind 'Blb', open-ended)
                | ('\\Brb'|'\\Brs') '{' expr '}' '{' expr '}'              (kind 'Brb', no condition)
    cond       := ['if(' ... ')'] application
    application:= plus | times | funclike | generic
    plus       := OPERAND '+' OPERAND ':' OPERAND
    times      := OPERAND ('\\times'|'x times sign') OPERAND ':' OPERAND
    funclike   := UPPER-NAME '(' args ')'            (args separated by ';')
    generic    := [OPERAND] '\\' OPNAME [OPERAND]
    OPERAND    := letter['_' digits] | digits

Simplifying assumption (deliberate, matches every example in the original codebase):
each comma-delimited item contains exactly one branch OR one operator application -
operators are never chained without a comma between them. This lets the parser be a
flat per-item classifier instead of a general expression scanner, which is most of
where the size/complexity of the original exprToDAG.ts came from.

\\Tc (arbitrary sub-chain wildcard) parses as an ordinary 1-operand application. Its
real semantics - "matches any sub-chain of operations", a sequence-variable - are NOT
modeled here. See README for why this is deferred.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import List, Optional, Tuple, Union

OPERAND = r"[a-zA-Z](?:_\d+)?|\d+"

NULLARY_OPERATORS = {"\\Or", "\\Ri", "\\Rq"}

_PLUS_RE = re.compile(rf"^\s*({OPERAND})\s*\+\s*({OPERAND})\s*:\s*({OPERAND})\s*$")
_TIMES_RE = re.compile(rf"^\s*({OPERAND})\s*(?:\\times|\u00d7)\s*({OPERAND})\s*:\s*({OPERAND})\s*$")
_FUNC_RE = re.compile(r"^\s*([A-Z][a-zA-Z0-9]*)\s*\(([^)]*)\)\s*$")
_GENERIC_RE = re.compile(rf"^\s*(?:({OPERAND})\s+)?\\(n?[A-Za-z]+)(?:\s+({OPERAND}))?\s*$")

_BRANCH_PREFIX_RE = re.compile(r"^\s*\\(Bb|Bs|Blb|Bls|Brb|Brs)\s*\{")
_BRANCH_KIND = {"Bb": "Bb", "Bs": "Bb", "Blb": "Blb", "Bls": "Blb", "Brb": "Brb", "Brs": "Brb"}


@dataclass(frozen=True)
class App:
    """A single operator application: an operator name plus 0-3 operand names."""
    op: str
    operands: Tuple[str, ...] = ()


@dataclass(frozen=True)
class Step:
    """One item in a chain: an ordinary operator application."""
    app: App


@dataclass(frozen=True)
class Branch:
    """One item in a chain: a branch. kind is 'Bb' | 'Blb' | 'Brb'. cond is None for 'Brb'."""
    kind: str
    cond: Optional[App]
    top: Tuple["Item", ...]
    bottom: Tuple["Item", ...]


Item = Union[Step, Branch]


class ParseError(ValueError):
    pass


def parse(expr: str) -> Tuple[Item, ...]:
    """Parse a full expression (or a rule's one side) into a tuple of Items."""
    items: List[Item] = []
    for chunk in _split_top_level_commas(expr):
        chunk = chunk.strip()
        if not chunk:
            continue
        branch = _try_parse_branch(chunk)
        items.append(branch if branch is not None else Step(_parse_application(chunk)))
    return tuple(items)


def _split_top_level_commas(expr: str) -> List[str]:
    """Split on commas that are not nested inside {...}."""
    parts: List[str] = []
    depth = 0
    start = 0
    for i, ch in enumerate(expr):
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
        elif ch == "," and depth == 0:
            parts.append(expr[start:i])
            start = i + 1
    parts.append(expr[start:])
    return parts


def _parse_braced(s: str, pos: int) -> Tuple[str, int]:
    """The next non-whitespace char at/after pos must be '{'. Returns
    (content, index-just-after-matching-'}')."""
    while pos < len(s) and s[pos].isspace():
        pos += 1
    if pos >= len(s) or s[pos] != "{":
        raise ParseError(f"Expected '{{' at position {pos} in {s!r}")
    depth = 0
    for i in range(pos, len(s)):
        if s[i] == "{":
            depth += 1
        elif s[i] == "}":
            depth -= 1
            if depth == 0:
                return s[pos + 1 : i], i + 1
    raise ParseError(f"Unbalanced '{{' starting at {pos} in {s!r}")


def _try_parse_branch(chunk: str) -> Optional[Branch]:
    m = _BRANCH_PREFIX_RE.match(chunk)
    if not m:
        return None
    kind = _BRANCH_KIND[m.group(1)]
    pos = m.end() - 1  # index of the opening '{'

    if kind == "Brb":
        top_src, pos = _parse_braced(chunk, pos)
        bottom_src, _ = _parse_braced(chunk, pos)
        return Branch(kind="Brb", cond=None, top=parse(top_src), bottom=parse(bottom_src))

    cond_src, pos = _parse_braced(chunk, pos)
    top_src, pos = _parse_braced(chunk, pos)
    bottom_src, _ = _parse_braced(chunk, pos)
    return Branch(kind=kind, cond=_parse_condition(cond_src), top=parse(top_src), bottom=parse(bottom_src))


def _parse_condition(cond: str) -> Optional[App]:
    text = cond.strip().strip(",").strip()
    if text.startswith("if(") and text.endswith(")"):
        text = text[3:-1].strip().strip(",").strip()
    if not text:
        return None
    return _parse_application(text)


def _parse_application(chunk: str) -> App:
    m = _PLUS_RE.match(chunk)
    if m:
        return App(op="\\+", operands=(m.group(1), m.group(2), m.group(3)))

    m = _TIMES_RE.match(chunk)
    if m:
        return App(op="\\times", operands=(m.group(1), m.group(2), m.group(3)))

    m = _FUNC_RE.match(chunk)
    if m:
        args = tuple(a.strip() for a in m.group(2).split(";") if a.strip())
        return App(op=m.group(1), operands=args)

    m = _GENERIC_RE.match(chunk)
    if m:
        before, op_name, after = m.group(1), m.group(2), m.group(3)
        op = "\\" + op_name
        if op in NULLARY_OPERATORS:
            return App(op=op, operands=())
        operands = tuple(x for x in (before, after) if x is not None)
        return App(op=op, operands=operands)

    raise ParseError(f"Cannot parse expression fragment: {chunk!r}")
