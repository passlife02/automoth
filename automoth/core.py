"""The three-machine pipeline in one call."""

from __future__ import annotations

from dataclasses import dataclass

from .dfa import DFA, build_dfa, minimize
from .nfa import NFA, build_nfa
from .parser import Node, parse


@dataclass(frozen=True)
class Bundle:
    pattern: str
    ast: Node
    nfa: NFA
    dfa: DFA
    minimal: DFA


def compile_pattern(pattern: str) -> Bundle:
    """Parse ``pattern`` and build its ε-NFA, DFA and minimal DFA."""

    ast = parse(pattern)
    nfa = build_nfa(ast)
    dfa = build_dfa(nfa)
    minimal = minimize(dfa)
    return Bundle(pattern=pattern, ast=ast, nfa=nfa, dfa=dfa, minimal=minimal)
