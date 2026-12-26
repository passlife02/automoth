"""Command-line front door for automoth."""

from __future__ import annotations

import argparse
import json
import os
import sys
from typing import Any, Sequence

from . import __version__, compile_pattern
from .charset import format_label
from .core import Bundle
from .dfa import DFA
from .html import write_html
from .nfa import AutomatonError
from .parser import RegexError

__all__ = ["main"]


def _color_enabled() -> bool:
    return sys.stdout.isatty() and os.environ.get("NO_COLOR") is None and os.environ.get("TERM") != "dumb"


def _paint(text: str, code: str, enabled: bool) -> str:
    return f"\x1b[{code}m{text}\x1b[0m" if enabled else text


def _set_text(states: Any) -> str:
    values = sorted(states)
    return "{" + ", ".join(str(v) for v in values) + "}" if values else "∅"


def _visible(text: str) -> str:
    if text == "":
        return "ε（空串）"
    out: list[str] = []
    for ch in text:
        cp = ord(ch)
        if ch == "\n":
            out.append("\\n")
        elif ch == "\r":
            out.append("\\r")
        elif ch == "\t":
            out.append("\\t")
        elif cp < 32 or cp == 127:
            out.append(f"\\x{cp:02x}")
        else:
            out.append(ch)
    return "".join(out)


def _path(dfa: DFA, text: str, limit: int = 26) -> str:
    names = dfa.names
    path = [names[state] for state in dfa.trace(text)]
    if len(path) <= limit:
        return " → ".join(path)
    head = limit // 2
    tail = limit - head
    return " → ".join(path[:head] + ["…"] + path[-tail:])


def _atoms_text(dfa: DFA, limit: int = 10) -> str:
    labels = [format_label(atom) for atom in dfa.atoms]
    shown = " · ".join(labels[:limit])
    if len(labels) > limit:
        shown += f" · …（共 {len(labels)} 类）"
    return shown


def _stats(dfa: DFA) -> dict[str, Any]:
    trap = "∅" in dfa.names
    return {
        "states": dfa.state_count,
        "live_states": dfa.state_count - (1 if trap else 0),
        "has_trap": trap,
        "transitions": dfa.state_count * len(dfa.atoms),
    }


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="automoth",
        description="automoth — 把正则编译成 ε-NFA、DFA 与最小 DFA 的零依赖命令行工作台。",
        epilog="示例：automoth '(a|b)*abb' abb aabb ab --html workbench.html",
    )
    parser.add_argument("pattern", help="要编译的正则表达式（始终按整串匹配；不支持 ^、$ 锚点）")
    parser.add_argument("inputs", nargs="*", help="要喂给自动机读带的测试串（可为空）")
    parser.add_argument("--html", metavar="FILE", help="把离线交互工作台写到 FILE（单文件、零网络请求）")
    parser.add_argument("--json", action="store_true", help="向标准输出打印机器可读 JSON")
    parser.add_argument("-v", "--verbose", action="store_true", help="同时打印 ε-NFA 的逐步活跃集")
    parser.add_argument("--version", action="version", version=f"automoth {__version__}")
    return parser


def _report_text(bundle: Bundle, args: argparse.Namespace, color: bool) -> tuple[list[str], bool]:
    nfa, dfa, minimal = bundle.nfa, bundle.dfa, bundle.minimal
    eps = sum(1 for edge in nfa.edges if edge.is_epsilon)
    symbol = len(nfa.edges) - eps
    shrink = int(round((1 - minimal.state_count / dfa.state_count) * 100))
    lines: list[str] = []
    lines.append(f"模式     /{bundle.pattern}/")
    lines.append(f"字母表   {len(dfa.atoms)} 个等价类：{_atoms_text(dfa)}")
    lines.append(f"ε-NFA    {nfa.state_count} 状态 · {len(nfa.edges)} 条边（字符 {symbol} / ε {eps}）")
    dfa_info, min_info = _stats(dfa), _stats(minimal)
    dfa_tail = " + 陷阱态 ∅" if dfa_info["has_trap"] else ""
    min_tail = " + 陷阱态 ∅" if min_info["has_trap"] else ""
    lines.append(f"DFA      {dfa_info['states']} 状态（{dfa_info['live_states']} 个活状态{dfa_tail}）")
    if shrink > 0:
        shrink_text = f"减少 {shrink}%（{dfa.state_count} → {minimal.state_count}）"
    else:
        shrink_text = "已是最小"
    lines.append(
        f"最小 DFA {min_info['states']} 状态（{min_info['live_states']} 个活状态{min_tail}）· 相对 DFA {shrink_text}"
    )

    consistent = True
    if args.inputs:
        lines.append("")
    for text in args.inputs:
        flags = (nfa.accepts(text), dfa.accepts(text), minimal.accepts(text))
        agree = flags[0] == flags[1] == flags[2]
        consistent = consistent and agree
        accepted = flags[1]
        mark = _paint("✓", "32;1", color) if accepted else _paint("×", "31;1", color)
        verdict = _paint("接受", "32;1", color) if accepted else _paint("拒绝", "31;1", color)
        lines.append(f"{mark} 输入 “{_visible(text)}” → {verdict}（{len(text)} 个字符）")
        nfa_trace = nfa.trace(text)
        if args.verbose:
            lines.append("  ε-NFA    " + " → ".join(_set_text(s) for s in nfa_trace))
        else:
            lines.append(f"  ε-NFA    终点活跃集 {_set_text(nfa_trace[-1])}")
        lines.append(f"  DFA      {_path(dfa, text)}  [{verdict}]")
        lines.append(f"  最小 DFA {_path(minimal, text)}  [{verdict}]")
        if not agree:
            culprit = _paint("⚠ 三台自动机的结果不一致——这是实现缺陷，请提交 issue。", "31;1", color)
            lines.append("  " + culprit)
        lines.append("")
    if args.inputs and lines[-1] == "":
        lines.pop()
    if not args.inputs:
        lines.append("")
        lines.append("提示：在模式后追加测试串即可验证，例如 automoth '(a|b)*abb' abb aabb ab")
    return lines, consistent


def _report_json(bundle: Bundle, args: argparse.Namespace) -> dict[str, Any]:
    nfa, dfa, minimal = bundle.nfa, bundle.dfa, bundle.minimal
    eps = sum(1 for edge in nfa.edges if edge.is_epsilon)
    shrink = int(round((1 - minimal.state_count / dfa.state_count) * 100))
    results: list[dict[str, Any]] = []
    consistent = True
    for text in args.inputs:
        values = {
            "nfa": nfa.accepts(text),
            "dfa": dfa.accepts(text),
            "minimal": minimal.accepts(text),
        }
        agree = values["nfa"] == values["dfa"] == values["minimal"]
        consistent = consistent and agree
        results.append({"input": text, **values, "consistent": agree})
    return {
        "pattern": bundle.pattern,
        "alphabet_atoms": [format_label(atom) for atom in dfa.atoms],
        "automata": {
            "nfa": {
                "states": nfa.state_count,
                "edges": len(nfa.edges),
                "symbol_edges": len(nfa.edges) - eps,
                "epsilon_edges": eps,
            },
            "dfa": _stats(dfa),
            "minimal": _stats(minimal),
        },
        "shrink_percent": shrink,
        "results": results,
        "consistent": consistent,
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    try:
        bundle = compile_pattern(args.pattern)
    except RegexError as exc:
        print(f"正则错误：{exc}", file=sys.stderr)
        return 2
    except AutomatonError as exc:
        print(f"规模超限：{exc}", file=sys.stderr)
        return 2

    written = None
    if args.html:
        try:
            written = write_html(bundle, args.html, input_text=args.inputs[0] if args.inputs else "")
        except OSError as exc:
            print(f"无法写入 {args.html}：{exc}", file=sys.stderr)
            return 2

    if args.json:
        if written is not None:
            print(f"工作台已写入：{written}", file=sys.stderr)
        report = _report_json(bundle, args)
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0 if report["consistent"] else 1

    color = _color_enabled()
    lines, consistent = _report_text(bundle, args, color)
    print("\n".join(lines))
    if written is not None:
        print(f"\n工作台已写入：{written}")
    return 0 if consistent else 1


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
