from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from automoth import compile_pattern
from automoth.html import build_workbench, render_html, write_html


class WorkbenchPayloadTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.bundle = compile_pattern("(a|b)*abb")
        cls.payload = build_workbench(cls.bundle, "abb\n")

    def test_meta(self) -> None:
        self.assertEqual(self.payload["pattern"], "(a|b)*abb")
        self.assertEqual(self.payload["input"], "abb\n")
        self.assertEqual(self.payload["maxInput"], 256)
        self.assertEqual(
            self.payload["meta"],
            {
                "nfaStates": 14,
                "nfaEdges": 16,
                "nfaSymbolEdges": 5,
                "nfaEpsilonEdges": 11,
                "dfaStates": 6,
                "minStates": 5,
                "dfaLive": 5,
                "minLive": 4,
                "atoms": 3,
                "shrink": 17,
                "minimized": True,
            },
        )

    def test_machine_shapes_and_coordinates(self) -> None:
        machines = self.payload["machines"]
        self.assertEqual(set(machines), {"nfa", "dfa", "min"})
        shapes = {"nfa": (14, 16), "dfa": (6, 16), "min": (5, 13)}
        for key, (count, edges) in shapes.items():
            with self.subTest(machine=key):
                machine = machines[key]
                self.assertEqual(len(machine["nodes"]), count)
                self.assertEqual(len(machine["edges"]), edges)
                self.assertGreaterEqual(machine["width"], 1080)
                self.assertGreaterEqual(machine["height"], 430)
                positions = [(node["x"], node["y"]) for node in machine["nodes"]]
                self.assertEqual(len(set(positions)), count, "nodes must not overlap")
                for x, y in positions:
                    self.assertGreater(x, 30)
                    self.assertLess(x, machine["width"] - 30)
                    self.assertGreater(y, 30)
                    self.assertLess(y, machine["height"] - 30)
                self.assertTrue(all(edge["eps"] is (key == "nfa" and edge["label"] == "ε") for edge in machine["edges"]))
                self.assertTrue(all(edge["label"] for edge in machine["edges"]))
                for edge in machine["edges"]:
                    self.assertTrue(0 <= edge["from"] < count)
                    self.assertTrue(0 <= edge["to"] < count)
                    if edge["eps"]:
                        self.assertIsNone(edge["ranges"])
                    else:
                        self.assertTrue(edge["ranges"])

    def test_dfa_and_minimal_payloads(self) -> None:
        dfa = self.payload["machines"]["dfa"]
        mn = self.payload["machines"]["min"]
        self.assertEqual([n["label"] for n in dfa["nodes"]], ["D0", "∅", "D2", "D3", "D4", "D5"])
        self.assertEqual([n["label"] for n in mn["nodes"]], ["M0", "∅", "M2", "M3", "M4"])
        self.assertEqual(dfa["accepting"], [5])
        self.assertEqual(mn["accepting"], [4])
        self.assertTrue(dfa["nodes"][0]["start"])
        self.assertTrue(mn["nodes"][0]["start"])
        self.assertEqual([n["label"] for n in dfa["nodes"] if n["trap"]], ["∅"])
        self.assertEqual([n["label"] for n in mn["nodes"] if n["trap"]], ["∅"])
        self.assertEqual([n["label"] for n in dfa["nodes"] if n["accepting"]], ["D5"])
        self.assertEqual([n["label"] for n in mn["nodes"] if n["accepting"]], ["M4"])
        # The trap is moved to its own right-hand column and the start to the left edge.
        for machine in (dfa, mn):
            trap = next(n for n in machine["nodes"] if n["trap"])
            start = machine["nodes"][machine["start"]]
            live = [n for n in machine["nodes"] if not n["trap"]]
            self.assertGreater(trap["x"], max(n["x"] for n in live))
            self.assertEqual(start["x"], min(n["x"] for n in machine["nodes"]))
        self.assertEqual(set(dfa["edges"][0]), {"from", "to", "label", "eps", "ranges"})

    def test_two_state_layouts(self) -> None:
        payload = build_workbench(compile_pattern("a"))
        for key in ("nfa", "dfa", "min"):
            machine = payload["machines"][key]
            positions = [(n["x"], n["y"]) for n in machine["nodes"]]
            self.assertEqual(len(set(positions)), len(positions))
            self.assertTrue(all(0 <= x <= machine["width"] and 0 <= y <= machine["height"] for x, y in positions))


class HtmlTests(unittest.TestCase):
    def test_document_is_self_contained_and_complete(self) -> None:
        bundle = compile_pattern("(a|b)*abb")
        doc = render_html(bundle, input_text="aabb")
        self.assertTrue(doc.startswith("<!doctype html>"))
        self.assertTrue(doc.rstrip().endswith("</html>"))
        self.assertIn('<html lang="zh-CN">', doc)
        self.assertIn('name="viewport"', doc)
        self.assertIn("<title>/(a|b)*abb/ · automoth 正则夜航工作台</title>", doc)
        self.assertIn("automoth 正则夜航工作台", doc)
        self.assertNotIn("__PATTERN__", doc)
        self.assertNotIn("__DATA__", doc)
        for forbidden in ("<script src=", '<link rel="stylesheet"', "@import", "fetch(", "XMLHttpRequest", "WebSocket("):
            self.assertNotIn(forbidden, doc)
        self.assertIn('id="stage"', doc)
        self.assertIn('id="inputText"', doc)
        self.assertIn('id="btnPlay"', doc)
        self.assertIn("function edgeGeometry", doc)
        self.assertIn("is-active", doc)

    def test_pattern_and_input_are_safe_in_markup(self) -> None:
        pattern = "</script><script>alert(1)</script>"
        bundle = compile_pattern(pattern)
        doc = render_html(bundle, input_text="</script>")
        self.assertNotIn(pattern, doc)
        self.assertNotIn("</script><script>alert(1)", doc)
        self.assertIn("&lt;/script&gt;", doc)
        self.assertIn("<\\/script>", doc)
        # The embedded JSON still decodes to the exact original pattern.
        self.assertIn('"pattern":"<\\/script><script>alert(1)<\\/script>"', doc)
        self.assertIn('"input":"<\\/script>"', doc)
        # Quotes in a pattern are escaped in the title and in the JSON.
        quoted = render_html(compile_pattern('a"b'))
        self.assertIn("&quot;", quoted)
        self.assertIn('"pattern":"a\\"b"', quoted)

    def test_unicode_seed_input(self) -> None:
        doc = render_html(compile_pattern("🙂+"), input_text="🙂🙂")
        self.assertIn('"pattern":"🙂+"', doc)
        self.assertIn('"input":"🙂🙂"', doc)
        self.assertIn("<title>/🙂+/", doc)

    def test_write_html(self) -> None:
        bundle = compile_pattern("a")
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "nested" / "deck.html"
            result = write_html(bundle, target, input_text="a")
            self.assertEqual(result, target)
            self.assertTrue(target.exists())
            text = target.read_text(encoding="utf-8")
            self.assertEqual(text, render_html(bundle, input_text="a"))
            self.assertNotIn("\r\n", text)


if __name__ == "__main__":
    unittest.main()
