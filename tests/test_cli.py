from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from automoth import __version__

ROOT = Path(__file__).resolve().parents[1]


def run_cli(*args: str) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    env["NO_COLOR"] = "1"
    return subprocess.run(
        [sys.executable, "-m", "automoth", *args],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=60,
    )


class CliTests(unittest.TestCase):
    def test_text_report(self) -> None:
        proc = run_cli("(a|b)*abb", "abb", "aabb", "ab", "babb")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        out = proc.stdout
        self.assertIn("模式     /(a|b)*abb/", out)
        self.assertIn("字母表   3 个等价类：[^ab] · a · b", out)
        self.assertIn("ε-NFA    14 状态 · 16 条边（字符 5 / ε 11）", out)
        self.assertIn("DFA      6 状态（5 个活状态 + 陷阱态 ∅）", out)
        self.assertIn("最小 DFA 5 状态（4 个活状态 + 陷阱态 ∅）· 相对 DFA 减少 17%（6 → 5）", out)
        self.assertIn("✓ 输入 “abb” → 接受（3 个字符）", out)
        self.assertIn("× 输入 “ab” → 拒绝（2 个字符）", out)
        self.assertIn("DFA      D0 → D2 → D4 → D5  [接受]", out)
        self.assertIn("最小 DFA M0 → M2 → M3 → M4  [接受]", out)
        self.assertIn("DFA      D0 → D2 → D4  [拒绝]", out)
        self.assertEqual(out.count("不一致"), 0)
        self.assertNotIn("\x1b[", out)

    def test_report_without_inputs_and_verbose(self) -> None:
        proc = run_cli("a?")
        self.assertEqual(proc.returncode, 0)
        self.assertIn("提示：", proc.stdout)
        proc = run_cli("a?", "a", "-v")
        self.assertEqual(proc.returncode, 0)
        self.assertIn("ε-NFA    {0, 1, 2} → {1, 3}", proc.stdout)
        self.assertIn("DFA      D0 → D2  [接受]", proc.stdout)

    def test_long_input_path_is_truncated(self) -> None:
        proc = run_cli("a*", "a" * 30)
        self.assertEqual(proc.returncode, 0)
        self.assertIn("30 个字符", proc.stdout)
        self.assertIn("…", proc.stdout)
        self.assertIn("→ 接受", proc.stdout)

    def test_special_characters_are_visible(self) -> None:
        proc = run_cli("a", "a\n", "\ta")
        self.assertEqual(proc.returncode, 0)
        self.assertIn("输入 “a\\n” → 拒绝（2 个字符）", proc.stdout)
        self.assertIn("输入 “\\ta” → 拒绝（2 个字符）", proc.stdout)
        proc = run_cli("", "")
        self.assertEqual(proc.returncode, 0)
        self.assertIn("输入 “ε（空串）” → 接受（0 个字符）", proc.stdout)

    def test_json_report(self) -> None:
        proc = run_cli("(a|b)*abb", "abb", "aabb", "ab", "--json")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        report = json.loads(proc.stdout)
        self.assertEqual(report["pattern"], "(a|b)*abb")
        self.assertEqual(report["alphabet_atoms"], ["[^ab]", "a", "b"])
        self.assertEqual(
            report["automata"],
            {
                "nfa": {"states": 14, "edges": 16, "symbol_edges": 5, "epsilon_edges": 11},
                "dfa": {"states": 6, "live_states": 5, "has_trap": True, "transitions": 18},
                "minimal": {"states": 5, "live_states": 4, "has_trap": True, "transitions": 15},
            },
        )
        self.assertEqual(report["shrink_percent"], 17)
        self.assertTrue(report["consistent"])
        self.assertEqual(
            report["results"],
            [
                {"input": "abb", "nfa": True, "dfa": True, "minimal": True, "consistent": True},
                {"input": "aabb", "nfa": True, "dfa": True, "minimal": True, "consistent": True},
                {"input": "ab", "nfa": False, "dfa": False, "minimal": False, "consistent": True},
            ],
        )
        proc = run_cli("a", "--json")
        compact = json.loads(proc.stdout)
        self.assertEqual(compact["results"], [])
        self.assertTrue(compact["consistent"])
        self.assertEqual(compact["automata"]["dfa"]["states"], 3)

    def test_html_output_and_report(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "deck.html"
            proc = run_cli("(a|b)*abb", "aabb", "--html", str(target))
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertTrue(target.exists())
            self.assertIn("工作台已写入：", proc.stdout)
            doc = target.read_text(encoding="utf-8")
            self.assertTrue(doc.startswith("<!doctype html>"))
            self.assertIn('"input":"aabb"', doc)
            self.assertIn("<title>/(a|b)*abb/", doc)
            self.assertNotIn("__DATA__", doc)

    def test_html_with_json_keeps_stdout_machine_readable(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "deck.html"
            proc = run_cli("a", "a", "--json", "--html", str(target))
            self.assertEqual(proc.returncode, 0, proc.stderr)
            report = json.loads(proc.stdout)
            self.assertTrue(report["consistent"])
            self.assertTrue(report["results"][0]["dfa"])
            self.assertIn("工作台已写入：", proc.stderr)
            self.assertTrue(target.exists())

    def test_invalid_pattern_exits_2(self) -> None:
        proc = run_cli("(")
        self.assertEqual(proc.returncode, 2)
        self.assertEqual(proc.stdout, "")
        self.assertIn("正则错误：", proc.stderr)
        self.assertIn("缺少右括号", proc.stderr)
        self.assertIn("第 1 列", proc.stderr)
        proc = run_cli("^a")
        self.assertEqual(proc.returncode, 2)
        self.assertIn("不支持锚点", proc.stderr)

    def test_size_guard_exits_2(self) -> None:
        proc = run_cli("((a{12}){12}){12}")
        self.assertEqual(proc.returncode, 2)
        self.assertEqual(proc.stdout, "")
        self.assertIn("规模超限：", proc.stderr)
        self.assertIn("600", proc.stderr)
        proc = run_cli("(a|b)*a(a|b){9}")
        self.assertEqual(proc.returncode, 2)
        self.assertIn("512", proc.stderr)

    def test_version(self) -> None:
        proc = run_cli("--version")
        self.assertEqual(proc.returncode, 0)
        self.assertEqual(proc.stdout.strip(), f"automoth {__version__}")
        self.assertEqual(__version__, "0.1.0")

    def test_unicode_input(self) -> None:
        proc = run_cli("🙂+", "🙂🙂", "x")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("输入 “🙂🙂” → 接受（2 个字符）", proc.stdout)
        self.assertIn("输入 “x” → 拒绝（1 个字符）", proc.stdout)


if __name__ == "__main__":
    unittest.main()
