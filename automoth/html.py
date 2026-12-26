"""Render the self-contained offline workbench (one HTML file, zero requests)."""

from __future__ import annotations

import html as html_lib
import json
from collections import deque
from pathlib import Path
from typing import Any, Iterable

from .charset import CharSet, format_label
from .core import Bundle
from .dfa import DFA
from .nfa import NFA

__all__ = ["build_workbench", "render_html", "write_html"]

_HERE = Path(__file__).resolve().parent
_TEMPLATE = _HERE / "templates" / "workbench.html"
_DATA_TOKEN = "__AUTOMOTH_DATA__"
_PATTERN_TOKEN = "__PATTERN__"


def _layout(
    count: int,
    graph_edges: Iterable[tuple[int, int]],
    start: int,
) -> tuple[list[tuple[float, float]], int, int]:
    """Rank nodes left-to-right by BFS distance and keep the layers tidy."""

    adjacency: list[set[int]] = [set() for _ in range(count)]
    for src, dst in graph_edges:
        if src != dst:
            adjacency[src].add(dst)
            adjacency[dst].add(src)
    rank = [-1] * count
    rank[start] = 0
    queue: deque[int] = deque([start])
    while queue:
        src = queue.popleft()
        for dst in sorted(adjacency[src]):
            if rank[dst] == -1:
                rank[dst] = rank[src] + 1
                queue.append(dst)
    max_rank = max(rank) if rank else 0
    for i in range(count):
        if rank[i] == -1:
            max_rank += 1
            rank[i] = max_rank
    layers: dict[int, list[int]] = {}
    for i in range(count):
        layers.setdefault(rank[i], []).append(i)
    number_of_ranks = max_rank + 1
    largest_layer = max(len(v) for v in layers.values()) if layers else 1
    width = max(1080, 180 + (number_of_ranks - 1) * 128)
    height = max(430, 170 + (largest_layer - 1) * 84)
    top, bottom = 150.0, float(height - 82)
    left = 96.0
    right = float(width - 96)

    for _ in range(2):
        for r in range(1, number_of_ranks):
            prev_pos = {node: i for i, node in enumerate(layers.get(r - 1, []))}
            current = layers.get(r, [])
            here = {node: i for i, node in enumerate(current)}

            def forward_key(node: int) -> tuple[float, int]:
                neighbours = [x for x in adjacency[node] if rank[x] == r - 1]
                if not neighbours:
                    return (float(here[node]), node)
                return (sum(prev_pos[x] for x in neighbours) / len(neighbours), node)

            current.sort(key=forward_key)
        for r in range(number_of_ranks - 2, -1, -1):
            next_pos = {node: i for i, node in enumerate(layers.get(r + 1, []))}
            current = layers.get(r, [])
            here = {node: i for i, node in enumerate(current)}

            def backward_key(node: int) -> tuple[float, int]:
                neighbours = [x for x in adjacency[node] if rank[x] == r + 1]
                if not neighbours:
                    return (float(here[node]), node)
                return (sum(next_pos[x] for x in neighbours) / len(neighbours), node)

            current.sort(key=backward_key)

    coords: list[tuple[float, float]] = [(0.0, 0.0)] * count
    for r in range(number_of_ranks):
        nodes = layers.get(r, [])
        if number_of_ranks == 1:
            x = width / 2
        else:
            x = left + r * (right - left) / (number_of_ranks - 1)
        for i, node in enumerate(nodes):
            if len(nodes) == 1:
                y = height / 2 if number_of_ranks == 1 else (top + bottom) / 2
            else:
                y = top + i * (bottom - top) / (len(nodes) - 1)
            coords[node] = (round(x, 1), round(y, 1))
    return coords, width, height


def _layout_dfa(
    count: int,
    graph_edges: Iterable[tuple[int, int]],
    start: int,
    trap: int | None,
) -> tuple[list[tuple[float, float]], int, int]:
    """Lay a DFA out like a reading path, with the dead state as an anchor.

    BFS over the live transitions gives the main progress direction.  The
    trap is the one state every missing transition falls into, so it gets a
    column of its own above the last rank instead of sitting in the middle of
    the live states.  The front-end draws its fan-in edges as raised arcs.
    """

    adjacency: list[set[int]] = [set() for _ in range(count)]
    for src, dst in graph_edges:
        if src == dst or src == trap or dst == trap:
            continue
        adjacency[src].add(dst)

    rank = [-1] * count
    if trap != start:
        rank[start] = 0
        queue: deque[int] = deque([start])
        while queue:
            src = queue.popleft()
            for dst in sorted(adjacency[src]):
                if rank[dst] == -1:
                    rank[dst] = rank[src] + 1
                    queue.append(dst)

    live = [i for i in range(count) if i != trap]
    max_rank = max((rank[i] for i in live if rank[i] >= 0), default=0)
    for i in live:
        if rank[i] == -1:
            max_rank += 1
            rank[i] = max_rank
    if trap is not None:
        if trap == start and not live:
            rank[trap] = 0
        else:
            max_rank += 1
            rank[trap] = max_rank
    max_rank = max(max_rank, max(rank, default=0))

    layers: dict[int, list[int]] = {}
    for i in range(count):
        layers.setdefault(rank[i], []).append(i)
    number_of_ranks = max_rank + 1
    live_largest = max(
        (len(nodes) for r, nodes in layers.items() if trap is None or r != rank[trap]),
        default=1,
    )
    width = max(1080, 180 + (number_of_ranks - 1) * 128)
    height = max(430, 170 + (live_largest - 1) * 84)
    top, bottom = 150.0, float(height - 82)
    mid = (top + bottom) / 2
    left, right = 96.0, float(width - 96)

    # Two barycentric sweeps reduce crossings between ranks.  The trap layer
    # stays a singleton and is excluded from the live ordering.
    for _ in range(2):
        for r in range(1, number_of_ranks):
            if trap is not None and r == rank[trap]:
                continue
            prev_pos = {node: i for i, node in enumerate(layers.get(r - 1, []))}
            current = layers.get(r, [])
            here = {node: i for i, node in enumerate(current)}

            def forward_key(node: int) -> tuple[float, int]:
                neighbours = [x for x in adjacency[node] if rank[x] == r - 1]
                if not neighbours:
                    return (float(here[node]), node)
                return (sum(prev_pos[x] for x in neighbours) / len(neighbours), node)

            current.sort(key=forward_key)
        for r in range(number_of_ranks - 2, -1, -1):
            if trap is not None and r == rank[trap]:
                continue
            next_pos = {node: i for i, node in enumerate(layers.get(r + 1, []))}
            current = layers.get(r, [])
            here = {node: i for i, node in enumerate(current)}

            def backward_key(node: int) -> tuple[float, int]:
                neighbours = [x for x in adjacency[node] if rank[x] == r + 1]
                if not neighbours:
                    return (float(here[node]), node)
                return (sum(next_pos[x] for x in neighbours) / len(neighbours), node)

            current.sort(key=backward_key)

    coords: list[tuple[float, float]] = [(0.0, 0.0)] * count
    for r in range(number_of_ranks):
        nodes = layers.get(r, [])
        if not nodes:
            continue
        if number_of_ranks == 1:
            x = width / 2
        else:
            x = left + r * (right - left) / (number_of_ranks - 1)
        for i, node in enumerate(nodes):
            if trap is not None and node == trap and r > 0:
                # Anchor above the last live column; loops have room overhead.
                y = min(mid, 108.0)
            elif len(nodes) == 1:
                y = mid
            elif len(nodes) == 2:
                gap = min(110.0, bottom - top)
                y = mid - gap / 2 + i * gap
            else:
                y = top + i * (bottom - top) / (len(nodes) - 1)
            coords[node] = (round(x, 1), round(y, 1))
    return coords, width, height


def _nfa_payload(nfa: NFA) -> dict[str, Any]:
    grouped: dict[tuple[int, int, bool], CharSet] = {}
    for edge in nfa.edges:
        key = (edge.src, edge.dst, edge.charset is None)
        if edge.charset is None:
            grouped.setdefault(key, CharSet())
        else:
            grouped[key] = grouped.get(key, CharSet()) | edge.charset
    edges: list[dict[str, Any]] = []
    for (src, dst, epsilon), charset in sorted(
        grouped.items(), key=lambda item: (item[0][0], item[0][1], item[0][2])
    ):
        if epsilon:
            edges.append({"from": src, "to": dst, "label": "ε", "eps": True, "ranges": None})
        else:
            edges.append(
                {
                    "from": src,
                    "to": dst,
                    "label": format_label(charset),
                    "eps": False,
                    "ranges": charset.to_json(),
                }
            )
    coords, width, height = _layout(nfa.state_count, [(e.src, e.dst) for e in nfa.edges], nfa.start)
    nodes = [
        {
            "id": i,
            "label": str(i),
            "x": coords[i][0],
            "y": coords[i][1],
            "start": i == nfa.start,
            "accepting": i == nfa.accept,
            "trap": False,
        }
        for i in range(nfa.state_count)
    ]
    return {
        "id": "nfa",
        "label": "ε-NFA",
        "kind": "nfa",
        "nodes": nodes,
        "edges": edges,
        "start": nfa.start,
        "accepting": [nfa.accept],
        "width": width,
        "height": height,
    }


def _dfa_payload(dfa: DFA, machine_id: str, label: str) -> dict[str, Any]:
    grouped: dict[tuple[int, int], CharSet] = {}
    for src, row in enumerate(dfa.transitions):
        for atom_idx, dst in enumerate(row):
            key = (src, dst)
            grouped[key] = grouped.get(key, CharSet()) | dfa.atoms[atom_idx]
    edges = [
        {
            "from": src,
            "to": dst,
            "label": format_label(charset),
            "eps": False,
            "ranges": charset.to_json(),
        }
        for (src, dst), charset in sorted(grouped.items())
    ]
    graph_edges = list(grouped.keys())
    trap = next((i for i, name in enumerate(dfa.names) if name == "∅"), None)
    coords, width, height = _layout_dfa(dfa.state_count, graph_edges, dfa.start, trap)
    nodes = [
        {
            "id": i,
            "label": dfa.names[i],
            "x": coords[i][0],
            "y": coords[i][1],
            "start": i == dfa.start,
            "accepting": i in dfa.accepting,
            "trap": dfa.names[i] == "∅",
        }
        for i in range(dfa.state_count)
    ]
    return {
        "id": machine_id,
        "label": label,
        "kind": "dfa",
        "nodes": nodes,
        "edges": edges,
        "start": dfa.start,
        "accepting": sorted(dfa.accepting),
        "width": width,
        "height": height,
    }


def build_workbench(bundle: Bundle, input_text: str = "") -> dict[str, Any]:
    """Assemble the JSON payload embedded in the HTML workbench."""

    nfa, dfa, minimal = bundle.nfa, bundle.dfa, bundle.minimal
    epsilon_edges = sum(1 for edge in nfa.edges if edge.is_epsilon)
    meta = {
        "nfaStates": nfa.state_count,
        "nfaEdges": len(nfa.edges),
        "nfaSymbolEdges": len(nfa.edges) - epsilon_edges,
        "nfaEpsilonEdges": epsilon_edges,
        "dfaStates": dfa.state_count,
        "minStates": minimal.state_count,
        "dfaLive": sum(1 for name in dfa.names if name != "∅"),
        "minLive": sum(1 for name in minimal.names if name != "∅"),
        "atoms": len(dfa.atoms),
        "shrink": int(round((1 - minimal.state_count / dfa.state_count) * 100)),
        "minimized": minimal.state_count < dfa.state_count,
    }
    return {
        "pattern": bundle.pattern,
        "input": input_text,
        "maxInput": 256,
        "machines": {
            "nfa": _nfa_payload(nfa),
            "dfa": _dfa_payload(dfa, "dfa", "DFA"),
            "min": _dfa_payload(minimal, "min", "最小 DFA"),
        },
        "meta": meta,
    }


def render_html(bundle: Bundle, input_text: str = "") -> str:
    """Return one complete offline HTML document for ``bundle``."""

    data = build_workbench(bundle, input_text)
    template = _TEMPLATE.read_text(encoding="utf-8")
    safe_pattern = html_lib.escape(bundle.pattern, quote=True)
    json_text = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    return template.replace(_PATTERN_TOKEN, safe_pattern).replace(_DATA_TOKEN, json_text)


def write_html(bundle: Bundle, destination: str | Path, input_text: str = "") -> Path:
    path = Path(destination)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(render_html(bundle, input_text), encoding="utf-8", newline="\n")
    return path
