"""Subset construction and Moore minimization."""

from __future__ import annotations

from dataclasses import dataclass

from .charset import MAX_CP, CharSet
from .nfa import AutomatonError, NFA

MAX_DFA_STATES = 512


def alphabet_atoms(nfa: NFA) -> tuple[CharSet, ...]:
    """Partition the whole Unicode range into classes indistinguishable to the NFA.

    Every endpoint of every edge label is a boundary.  Elementary intervals
    with the same membership signature are merged, which usually leaves only a
    handful of atoms (e.g. ``a``, ``b`` and "everything else").
    """

    labels: list[CharSet] = []
    boundaries: set[int] = {0, MAX_CP + 1}
    for edge in nfa.edges:
        if edge.charset is None:
            continue
        labels.append(edge.charset)
        for lo, hi in edge.charset.ranges:
            boundaries.add(lo)
            boundaries.add(hi + 1)
    points = sorted(boundaries)
    groups: dict[tuple[bool, ...], CharSet] = {}
    for k in range(len(points) - 1):
        lo, hi = points[k], points[k + 1] - 1
        if lo > hi:
            continue
        signature = tuple(label.contains(lo) for label in labels)
        piece = CharSet.from_range(lo, hi)
        if signature in groups:
            groups[signature] = groups[signature] | piece
        else:
            groups[signature] = piece
    return tuple(groups.values())


@dataclass(frozen=True)
class DFA:
    atoms: tuple[CharSet, ...]
    start: int
    accepting: frozenset[int]
    transitions: tuple[tuple[int, ...], ...]  # transitions[state][atom] -> state
    names: tuple[str, ...]
    subsets: tuple[frozenset[int], ...] | None = None

    @property
    def state_count(self) -> int:
        return len(self.transitions)

    def atom_index(self, cp: int) -> int | None:
        for idx, atom in enumerate(self.atoms):
            if atom.contains(cp):
                return idx
        return None

    def step(self, state: int, cp: int) -> int:
        idx = self.atom_index(cp)
        if idx is None:  # pragma: no cover - atoms always cover the alphabet
            raise RuntimeError("alphabet atoms do not cover the code point")
        return self.transitions[state][idx]

    def trace(self, text: str) -> list[int]:
        state = self.start
        out = [state]
        for ch in text:
            state = self.step(state, ord(ch))
            out.append(state)
        return out

    def accepts(self, text: str) -> bool:
        state = self.start
        for ch in text:
            state = self.step(state, ord(ch))
        return state in self.accepting


def build_dfa(nfa: NFA) -> DFA:
    """Determinize ``nfa`` with the subset construction (complete DFA)."""

    atoms = alphabet_atoms(nfa)
    reps = [atom.minimum for atom in atoms]
    start_set = nfa.epsilon_closure([nfa.start])
    subsets: list[frozenset[int]] = [start_set]
    index: dict[frozenset[int], int] = {start_set: 0}
    rows: list[tuple[int, ...]] = []

    cursor = 0
    while cursor < len(subsets):
        subset = subsets[cursor]
        row: list[int] = []
        for rep in reps:
            moved = nfa.move(subset, rep)
            target = nfa.epsilon_closure(moved) if moved else frozenset()
            if target not in index:
                if len(subsets) >= MAX_DFA_STATES:
                    raise AutomatonError(
                        f"确定化后的 DFA 状态数超过上限 {MAX_DFA_STATES}；"
                        "请缩短正则、减少嵌套量词，或拆分匹配"
                    )
                index[target] = len(subsets)
                subsets.append(target)
            row.append(index[target])
        rows.append(tuple(row))
        cursor += 1

    names = tuple("∅" if not subset else f"D{i}" for i, subset in enumerate(subsets))
    accepting = frozenset(i for i, subset in enumerate(subsets) if nfa.accept in subset)
    return DFA(
        atoms=atoms,
        start=0,
        accepting=accepting,
        transitions=tuple(rows),
        names=names,
        subsets=tuple(subsets),
    )


def minimize(dfa: DFA) -> DFA:
    """Moore partition refinement: the unique minimal complete DFA."""

    n = dfa.state_count
    block = [1 if i in dfa.accepting else 0 for i in range(n)]

    while True:
        ids: dict[tuple[bool, tuple[int, ...]], int] = {}
        new_block: list[int] = []
        for i in range(n):
            signature = (i in dfa.accepting, tuple(block[t] for t in dfa.transitions[i]))
            if signature not in ids:
                ids[signature] = len(ids)
            new_block.append(ids[signature])
        if len(ids) == len(set(block)):
            block = new_block
            break
        block = new_block

    rep: dict[int, int] = {}
    for i, b in enumerate(block):
        rep.setdefault(b, i)

    # Number blocks by a BFS from the start block so "M0" is always the start.
    start_block = block[dfa.start]
    order = [start_block]
    position = {start_block: 0}
    queue = 0
    while queue < len(order):
        b = order[queue]
        queue += 1
        for t in dfa.transitions[rep[b]]:
            tb = block[t]
            if tb not in position:
                position[tb] = len(order)
                order.append(tb)
    for b in sorted(set(block)):
        if b not in position:
            position[b] = len(order)
            order.append(b)

    transitions = tuple(
        tuple(position[block[t]] for t in dfa.transitions[rep[b]]) for b in order
    )
    accepting = frozenset(
        position[b] for b in order if rep[b] in dfa.accepting
    )
    names = [f"M{i}" for i in range(len(order))]
    for b in order:
        members = [s for s in range(n) if block[s] == b]
        is_trap = any(dfa.names[s] == "∅" for s in members)
        if dfa.subsets is not None:
            is_trap = is_trap or any(not dfa.subsets[s] for s in members)
        if is_trap:
            names[position[b]] = "∅"

    return DFA(
        atoms=dfa.atoms,
        start=0,
        accepting=accepting,
        transitions=transitions,
        names=tuple(names),
        subsets=None,
    )
