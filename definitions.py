"""
The project's real definitions (converted from definitions.ts) - equivalence
rules that define concepts, structured identically to axioms.py. Also rule
patterns: register with Prover.add_rules(patterns(DEFINITIONS)).
"""

from __future__ import annotations

from typing import List

from .rules import Rule

DEFINITIONS: List[Rule] = [
    Rule(
        id='def-pe-oe-same', name='Pe/Oe same node', type='definition', category='relationships',
        description='Definition: Pe same node as Oe same node',
        left=', \\Blb{i \\Pe i}{,}{,}', right=', \\Blb{i \\Oe i}{,}{,}',
        section='Definition of Relationships', subsection='Definition of node value comparison',
    ),
    Rule(
        id='def-pe-branch', name='Pe same node proposition', type='definition', category='relationships',
        description='Definition: i Pe i as branch',
        left=',i \\Pe i,', right=', \\Bb{i \\Pe i}{,}{,\\Or,},',
        section='Definition of Relationships', subsection='Definition of node value comparison',
    ),
    Rule(
        id='def-pe-oe-diff', name='Pe/Oe different nodes', type='definition', category='relationships',
        description='Definition: Pe different nodes as Oe different nodes',
        left=', \\Blb{i \\Pe j}{,}{,}', right=', \\Blb{i \\Oe j}{,}{,}',
        section='Definition of Relationships', subsection='Definition of node value comparison',
    ),
    Rule(
        id='def-pe-diff-branch', name='Pe different nodes proposition', type='definition', category='relationships',
        description='Definition: i Pe j as branch',
        left=',i \\Pe j,', right=', \\Bb{i \\Pe j}{,}{,\\Or,},',
        section='Definition of Relationships', subsection='Definition of node value comparison',
    ),
    Rule(
        id='def-npe', name='nPe definition', type='definition', category='relationships',
        description='Definition: i nPe j',
        left=',i \\nPe j,', right=', \\Bb{i \\Pe j}{,\\Or,}{,},',
        section='Definition of Relationships', subsection='Definition of node value comparison',
    ),
]
