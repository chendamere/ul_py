"""
Parser for the project's LaTeX theorem-chapter format (chapter/section/subsection
headers, `\\[left \\Rq right\\]` statements, optional `proof:` + `\\begin{math}...
\\end{math}` step chains) - converts a chapter's raw .tex text into ProvenTheorem
records with the full step-by-step derivation, not just the final left/right.

`\\Rq` plays two roles in the source: it's the "therefore" connective separating
a statement's two sides and separating consecutive proof lines, matching how
axioms.ts/theorems.ts were themselves extracted from these same chapters (their
leftSide/rightSide is exactly this split, minus the proof steps).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import List, Optional

_TOKEN_RE = re.compile(
    r"\\chapter\{(?P<chapter>[^}]*)\}"
    r"|\\section\{(?P<section>[^}]*)\}"
    r"|\\subsection\{(?P<subsection>[^}]*)\}"
    r"|\\\[(?P<stmt>.*?)\\\]"
    r"|\\begin\{math\}(?P<math>.*?)\\end\{math\}",
    re.DOTALL,
)

_LINEBREAK_RE = re.compile(r"\\{2,}")


@dataclass
class ProvenTheorem:
    name: str  # "chapter / section / subsection #n"
    left: str
    right: str
    steps: List[str] = field(default_factory=list)  # full chain, left==steps[0], right==steps[-1]


def _split_top_level(text: str, marker: str = "\\Rq") -> List[str]:
    """Split text on `marker` wherever it occurs outside {...} nesting."""
    parts: List[str] = []
    depth = 0
    start = 0
    i = 0
    n = len(text)
    mlen = len(marker)
    while i < n:
        c = text[i]
        if c == "{":
            depth += 1
            i += 1
        elif c == "}":
            depth -= 1
            i += 1
        elif depth == 0 and text.startswith(marker, i) and not (
            i + mlen < n and text[i + mlen].isalpha()
        ):
            parts.append(text[start:i])
            i += mlen
            start = i
        else:
            i += 1
    parts.append(text[start:])
    return parts


def _clean(text: str) -> str:
    return _LINEBREAK_RE.sub("", text).strip()


def parse_tex_chapter(text: str) -> List[ProvenTheorem]:
    chapter = section = subsection = ""
    counter = 0
    results: List[ProvenTheorem] = []
    current: Optional[ProvenTheorem] = None

    for m in _TOKEN_RE.finditer(text):
        if m.group("chapter") is not None:
            chapter, section, subsection = m.group("chapter").strip(), "", ""
        elif m.group("section") is not None:
            section, subsection = m.group("section").strip(), ""
        elif m.group("subsection") is not None:
            subsection = m.group("subsection").strip()
        elif m.group("stmt") is not None:
            if current is not None:
                results.append(current)
            sides = _split_top_level(m.group("stmt"))
            left = _clean(sides[0]) if sides else ""
            right = _clean(sides[1]) if len(sides) > 1 else ""
            counter += 1
            name = " / ".join(p for p in (chapter, section, subsection) if p) + f" #{counter}"
            current = ProvenTheorem(name=name, left=left, right=right, steps=[])
        elif m.group("math") is not None and current is not None and not current.steps:
            segments = _split_top_level(m.group("math"))
            raw = [_clean(s) for s in segments]
            if raw and raw[0]:
                steps = [raw[0]] + raw[1:]
            else:
                steps = [current.left] + raw[1:]
            current.steps = [s for s in steps if s]

    if current is not None:
        results.append(current)
    return results


def parse_tex_file(path: str) -> List[ProvenTheorem]:
    with open(path, encoding="utf-8") as f:
        return parse_tex_chapter(f.read())
