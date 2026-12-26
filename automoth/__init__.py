"""automoth — a tiny regex-to-automata workbench with no dependencies."""

from .core import Bundle, compile_pattern
from .dfa import DFA, alphabet_atoms, build_dfa, minimize
from .nfa import NFA, AutomatonError, Edge, build_nfa
from .parser import RegexError, parse

__version__ = "0.1.0"

__all__ = [
    "AutomatonError",
    "Bundle",
    "DFA",
    "Edge",
    "NFA",
    "RegexError",
    "alphabet_atoms",
    "build_dfa",
    "build_nfa",
    "compile_pattern",
    "minimize",
    "parse",
    "version",
]

version = __version__
