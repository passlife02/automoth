"""Thompson construction: regular expression AST → ε-NFA."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

from .charset import CharSet
from .parser import Alt, Chars, Concat, Empty, Node, Opt, Plus, Star

MAX_NFA_STATES = 600


class AutomatonError(ValueError):
    """Raised when an automaton would exceed the workbench's size guards."""


@dataclass(frozen=True)
class Edge:
    src: int
    dst: int
    charset: CharSet | None  # None means an ε (epsilon) transition

    @property
    def is_epsilon(self) -> bool:
        return self.charset is None


@dataclass(frozen=True)
class NFA:
    state_count: int
    start: int
    accept: int
    edges: tuple[Edge, ...]
    eps_adj: tuple[tuple[int, ...], ...]
    sym_adj: tuple[tuple[Edge, ...], ...]

    # ------------------------------------------------------------------ simulation
    def epsilon_closure(self, states: Iterable[int]) -> frozenset[int]:
        """All states reachable from ``states`` by ε moves, including them."""

        seen = set(states)
        stack = list(seen)
        while stack:
            s = stack.pop()
            for dst in self.eps_adj[s]:
                if dst not in seen:
                    seen.add(dst)
                    stack.append(dst)
        return frozenset(seen)

    def move(self, states: Iterable[int], cp: int) -> frozenset[int]:
        """Consume one code point from ``states`` without taking ε-closure."""

        out: set[int] = set()
        for s in states:
            for edge in self.sym_adj[s]:
                if edge.charset is not None and edge.charset.contains(cp):
                    out.add(edge.dst)
        return frozenset(out)

    def step(self, states: Iterable[int], cp: int) -> frozenset[int]:
        return self.epsilon_closure(self.move(states, cp))

    def trace(self, text: str) -> list[frozenset[int]]:
        cur = self.epsilon_closure([self.start])
        out = [cur]
        for ch in text:
            cur = self.step(cur, ord(ch))
            out.append(cur)
        return out

    def accepts(self, text: str) -> bool:
        cur: frozenset[int] = self.epsilon_closure([self.start])
        for ch in text:
            cur = self.step(cur, ord(ch))
            if not cur:
                return False
        return self.accept in cur


class _ThompsonBuilder:
    def __init__(self) -> None:
        self.count = 0
        self.edges: list[Edge] = []

    def fresh(self) -> int:
        if self.count >= MAX_NFA_STATES:
            raise AutomatonError(
                f"展开后的 ε-NFA 状态数超过上限 {MAX_NFA_STATES}；请缩短正则或减少量词嵌套"
            )
        idx = self.count
        self.count += 1
        return idx

    def epsilon(self, src: int, dst: int) -> None:
        self.edges.append(Edge(src, dst, None))

    def symbol(self, src: int, dst: int, charset: CharSet) -> None:
        self.edges.append(Edge(src, dst, charset))

    def build(self, node: Node) -> tuple[int, int]:
        if isinstance(node, Empty):
            s, t = self.fresh(), self.fresh()
            self.epsilon(s, t)
            return s, t
        if isinstance(node, Chars):
            s, t = self.fresh(), self.fresh()
            self.symbol(s, t, node.charset)
            return s, t
        if isinstance(node, Concat):
            first = self.build(node.parts[0])
            start, end = first
            for part in node.parts[1:]:
                ns, ne = self.build(part)
                self.epsilon(end, ns)
                end = ne
            return start, end
        if isinstance(node, Alt):
            s, t = self.fresh(), self.fresh()
            for option in node.options:
                ns, ne = self.build(option)
                self.epsilon(s, ns)
                self.epsilon(ne, t)
            return s, t
        if isinstance(node, Star):
            s, t = self.fresh(), self.fresh()
            cs, ce = self.build(node.child)
            self.epsilon(s, cs)
            self.epsilon(s, t)
            self.epsilon(ce, cs)
            self.epsilon(ce, t)
            return s, t
        if isinstance(node, Plus):
            s, t = self.fresh(), self.fresh()
            cs, ce = self.build(node.child)
            self.epsilon(s, cs)
            self.epsilon(ce, cs)
            self.epsilon(ce, t)
            return s, t
        if isinstance(node, Opt):
            s, t = self.fresh(), self.fresh()
            cs, ce = self.build(node.child)
            self.epsilon(s, cs)
            self.epsilon(s, t)
            self.epsilon(ce, t)
            return s, t
        raise TypeError(f"unknown AST node: {node!r}")


def build_nfa(ast: Node) -> NFA:
    """Build an ε-NFA for ``ast`` using Thompson's construction."""

    builder = _ThompsonBuilder()
    start, accept = builder.build(ast)
    edges = tuple(builder.edges)
    eps: list[list[int]] = [[] for _ in range(builder.count)]
    sym: list[list[Edge]] = [[] for _ in range(builder.count)]
    for e in edges:
        if e.charset is None:
            eps[e.src].append(e.dst)
        else:
            sym[e.src].append(e)
    return NFA(
        state_count=builder.count,
        start=start,
        accept=accept,
        edges=edges,
        eps_adj=tuple(tuple(x) for x in eps),
        sym_adj=tuple(tuple(x) for x in sym),
    )
