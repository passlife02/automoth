from __future__ import annotations

import random
import re
import unittest

from automoth import AutomatonError, Bundle, compile_pattern
from automoth.dfa import MAX_DFA_STATES, build_dfa, minimize
from automoth.nfa import MAX_NFA_STATES, build_nfa
from automoth.parser import parse


class EngineTests(unittest.TestCase):
    def test_reference_pattern_metrics(self) -> None:
        bundle = compile_pattern("(a|b)*abb")
        self.assertIsInstance(bundle, Bundle)
        self.assertEqual(bundle.nfa.state_count, 14)
        self.assertEqual(len(bundle.nfa.edges), 16)
        self.assertEqual(sum(1 for edge in bundle.nfa.edges if edge.is_epsilon), 11)
        self.assertEqual(bundle.dfa.state_count, 6)
        self.assertEqual(len(bundle.dfa.atoms), 3)
        self.assertEqual(bundle.minimal.state_count, 5)
        self.assertEqual(len(bundle.minimal.atoms), 3)
        self.assertEqual(bundle.dfa.names, ("D0", "∅", "D2", "D3", "D4", "D5"))
        self.assertEqual(bundle.minimal.names, ("M0", "∅", "M2", "M3", "M4"))
        self.assertEqual(bundle.dfa.trace("abb"), [0, 2, 4, 5])
        self.assertEqual(bundle.minimal.trace("abb"), [0, 2, 3, 4])
        self.assertIn(bundle.nfa.accept, bundle.nfa.trace("abb")[-1])
        self.assertEqual(bundle.nfa.epsilon_closure([bundle.nfa.start]), frozenset({0, 1, 2, 4, 6, 8}))

    def test_acceptance_table(self) -> None:
        bundle = compile_pattern("(a|b)*abb")
        table = {
            "abb": True,
            "aabb": True,
            "babb": True,
            "ab": False,
            "": False,
            "b": False,
            "abba": False,
            "abbb": False,
            "a": False,
            "abababb": True,
            "中国abb": False,
        }
        for text, expected in table.items():
            with self.subTest(text=text):
                self.assertEqual(bundle.nfa.accepts(text), expected)
                self.assertEqual(bundle.dfa.accepts(text), expected)
                self.assertEqual(bundle.minimal.accepts(text), expected)
                self.assertEqual(len(bundle.nfa.trace(text)), len(text) + 1)
                self.assertEqual(len(bundle.dfa.trace(text)), len(text) + 1)
                self.assertEqual(len(bundle.minimal.trace(text)), len(text) + 1)

    def test_small_pattern_statistics(self) -> None:
        expected = {
            "": (2, 2, 2),
            "a": (2, 3, 3),
            "a?": (4, 3, 3),
            "a*": (4, 3, 2),
            "a+": (4, 3, 3),
            "a{2,3}": (8, 5, 5),
            r"\d+\.\d+": (10, 5, 5),
            "🙂+": (4, 3, 3),
            "()": (2, 2, 2),
            "a|": (6, 3, 3),
        }
        for pattern, (nfa_n, dfa_n, min_n) in expected.items():
            with self.subTest(pattern=pattern):
                bundle = compile_pattern(pattern)
                self.assertEqual(
                    (bundle.nfa.state_count, bundle.dfa.state_count, bundle.minimal.state_count),
                    (nfa_n, dfa_n, min_n),
                )

    def test_semantic_edge_cases(self) -> None:
        bundle = compile_pattern("")
        for text in ("", "a", "🙂", "\n"):
            self.assertEqual(bundle.nfa.accepts(text), text == "")
            self.assertEqual(bundle.dfa.accepts(text), text == "")
            self.assertEqual(bundle.minimal.accepts(text), text == "")
        empty_language = compile_pattern(r"[^\x00-\U0010FFFF]")
        self.assertEqual(empty_language.minimal.names, ("∅",))
        self.assertEqual(empty_language.minimal.state_count, 1)
        self.assertEqual(empty_language.minimal.accepting, frozenset())
        for text in ("", "a", "🙂"):
            self.assertFalse(empty_language.nfa.accepts(text))
            self.assertFalse(empty_language.dfa.accepts(text))
            self.assertFalse(empty_language.minimal.accepts(text))
        dot = compile_pattern(".")
        for text in ("a", "\n", "🙂", "中"):
            self.assertTrue(dot.dfa.accepts(text))
        self.assertFalse(dot.dfa.accepts(""))
        self.assertFalse(dot.dfa.accepts("ab"))
        digits = compile_pattern(r"\d+")
        self.assertTrue(digits.dfa.accepts("0123456789"))
        self.assertFalse(digits.dfa.accepts("１２３"))
        self.assertFalse(digits.dfa.accepts(""))
        a3 = compile_pattern("a{3}")
        for text, expected in (("", False), ("aa", False), ("aaa", True), ("aaaa", False)):
            self.assertEqual(a3.minimal.accepts(text), expected)
        star = compile_pattern("(a|b)*abb")
        self.assertTrue(star.nfa.accepts("abb"))

    def test_alphabet_atoms_are_a_partition(self) -> None:
        probes = [0, 9, 10, 31, 32, 47, 48, 57, 58, 64, 65, 90, 91, 95, 96, 97, 98, 99, 122, 123, 127, 128, 0x4E2D, 0x1F642, 0x10FFFF]
        for pattern in ("(a|b)*abb", r"\d+\.\d+", "[^a]", "", "🙂+"):
            with self.subTest(pattern=pattern):
                dfa = compile_pattern(pattern).dfa
                for cp in probes:
                    hits = [i for i, atom in enumerate(dfa.atoms) if atom.contains(cp)]
                    self.assertEqual(len(hits), 1, f"cp U+{cp:04X} should be in exactly one atom")
                    self.assertEqual(dfa.atom_index(cp), hits[0])
                    ch = chr(cp)
                    for state in range(dfa.state_count):
                        self.assertEqual(dfa.step(state, cp), dfa.transitions[state][hits[0]])
                for row in dfa.transitions:
                    self.assertEqual(len(row), len(dfa.atoms))
                    self.assertTrue(all(0 <= nxt < dfa.state_count for nxt in row))
        # All atoms partition the whole alphabet.
        dfa = compile_pattern(r"\d+\.\d+").dfa
        union = None
        for atom in dfa.atoms:
            union = atom if union is None else union | atom
        self.assertEqual(len(union), 0x110000)
        self.assertEqual(sum(len(atom) for atom in dfa.atoms), 0x110000)

    def test_nfa_trace_and_step(self) -> None:
        nfa = compile_pattern("a?b").nfa
        start = nfa.epsilon_closure([nfa.start])
        self.assertIn(nfa.start, start)
        after_b = nfa.step(start, ord("b"))
        self.assertIn(nfa.accept, after_b)
        self.assertNotIn(nfa.accept, start)
        self.assertEqual(nfa.move(start, ord("x")), frozenset())
        self.assertEqual(nfa.step(start, ord("x")), frozenset())
        self.assertEqual(nfa.trace("b")[-1], after_b)
        self.assertFalse(nfa.accepts(""))
        self.assertTrue(nfa.accepts("b"))
        self.assertTrue(nfa.accepts("ab"))
        self.assertFalse(nfa.accepts("a"))

    def test_minimize_idempotent_and_language_preserving(self) -> None:
        rng = random.Random(7)
        for pattern in ("(a|b)*abb", "a?", "a{2,3}", r"\d+\.\d+", "[^a]", "a|b"):
            with self.subTest(pattern=pattern):
                bundle = compile_pattern(pattern)
                mm = minimize(bundle.minimal)
                self.assertEqual(mm.state_count, bundle.minimal.state_count)
                self.assertEqual(len(mm.accepting), len(bundle.minimal.accepting))
                for _ in range(40):
                    text = "".join(rng.choice("ab.01x ") for _ in range(rng.randint(0, 8)))
                    self.assertEqual(mm.accepts(text), bundle.minimal.accepts(text))
                for row in mm.transitions:
                    self.assertEqual(len(row), len(mm.atoms))

    def test_guards_and_limits(self) -> None:
        self.assertEqual(MAX_NFA_STATES, 600)
        self.assertEqual(MAX_DFA_STATES, 512)
        with self.assertRaises(AutomatonError) as ctx:
            compile_pattern("((a{12}){12}){12}")
        self.assertIn("ε-NFA", ctx.exception.args[0])
        self.assertIn("600", ctx.exception.args[0])
        for pattern in ("(a|b)*a(a|b){9}", "(a|b)*a(a|b){10}"):
            with self.subTest(pattern=pattern):
                with self.assertRaises(AutomatonError) as ctx:
                    compile_pattern(pattern)
                self.assertIn("DFA", ctx.exception.args[0])
                self.assertIn("512", ctx.exception.args[0])
        # Building the pieces directly preserves the same guards.
        ast = parse("((a{12}){12}){12}")
        with self.assertRaises(AutomatonError):
            build_nfa(ast)
        bundle = compile_pattern("(a|b)*a(a|b){7}")
        self.assertLessEqual(bundle.dfa.state_count, MAX_DFA_STATES)
        self.assertLessEqual(bundle.nfa.state_count, MAX_NFA_STATES)

    def test_seeded_differential_fuzz_against_re(self) -> None:
        rng = random.Random(20261226)
        base_atoms = ["a", "b", "0", "_", " ", "中", "🙂", r"\.", r"\n", ".", "[ab]", "[^a]", "[a-c0-2]", r"\d", r"\D", r"\w", r"\W", r"\s", r"\S"]
        quantifiers = ["*", "+", "?", "{0,2}", "{1,2}", "{2}"]

        def piece(depth: int) -> str:
            if depth > 0 and rng.random() < 0.45:
                atom = "(?:" + alt(depth - 1) + ")"
            else:
                atom = rng.choice(base_atoms)
            if rng.random() < 0.42:
                atom += rng.choice(quantifiers)
            return atom

        def concat(depth: int) -> str:
            return "".join(piece(depth) for _ in range(rng.randint(1, 2)))

        def alt(depth: int) -> str:
            return "|".join(concat(depth) for _ in range(rng.randint(1, 2)))

        alphabet = ["a", "b", "c", "0", "2", "_", " ", ".", "\n", "中", "🙂"]
        checked = 0
        for _ in range(180):
            pattern = alt(2)
            try:
                bundle = compile_pattern(pattern)
            except AutomatonError:
                continue
            checked += 1
            for _ in range(14):
                text = "".join(rng.choice(alphabet) for _ in range(rng.randint(0, 5)))
                expected = re.fullmatch(pattern, text, re.DOTALL | re.ASCII) is not None
                self.assertEqual(bundle.nfa.accepts(text), expected, f"pattern={pattern!r} text={text!r}")
                self.assertEqual(bundle.dfa.accepts(text), expected, f"pattern={pattern!r} text={text!r}")
                self.assertEqual(bundle.minimal.accepts(text), expected, f"pattern={pattern!r} text={text!r}")
        self.assertGreaterEqual(checked, 140)


if __name__ == "__main__":
    unittest.main()
