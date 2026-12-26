from __future__ import annotations

import unittest

from automoth.charset import (
    ANY,
    DIGIT,
    NOT_DIGIT,
    NOT_SPACE,
    NOT_WORD,
    SPACE,
    WORD,
    CharSet,
    format_label,
)


class CharSetTests(unittest.TestCase):
    def test_empty_set(self) -> None:
        empty = CharSet()
        self.assertTrue(empty.is_empty)
        self.assertFalse(empty)
        self.assertEqual(len(empty), 0)
        self.assertEqual(list(empty), [])
        self.assertNotIn("a", empty)
        self.assertEqual(empty.to_json(), [])
        with self.assertRaises(ValueError):
            _ = empty.minimum

    def test_intervals_are_sorted_and_merged(self) -> None:
        cs = CharSet([(100, 110), (0, 5), (6, 8), (105, 120), (200, 190)])
        self.assertEqual(cs.ranges, ((0, 8), (100, 120)))
        self.assertEqual(len(cs), 9 + 21)
        self.assertEqual(cs.to_json(), [[0, 8], [100, 120]])
        self.assertEqual(cs.minimum, 0)

    def test_builders_and_membership(self) -> None:
        self.assertIn("a", CharSet.from_char("a"))
        self.assertIn(ord("a"), CharSet.from_char("a"))
        self.assertIn("🙂", CharSet.from_char("🙂"))
        self.assertIn("a", CharSet.from_range("a", "c"))
        self.assertNotIn("d", CharSet.from_range("a", "c"))
        self.assertFalse("ab" in CharSet.from_range("a", "c"))
        self.assertFalse(1.5 in CharSet.from_range("a", "c"))
        with self.assertRaises(ValueError):
            CharSet.from_char(-1)
        with self.assertRaises(ValueError):
            CharSet.from_char(0x110000)
        with self.assertRaises(ValueError):
            CharSet.from_range("z", "a")

    def test_out_of_range_intervals_are_clamped(self) -> None:
        self.assertEqual(CharSet([(-10, 2)]).ranges, ((0, 2),))
        self.assertEqual(CharSet([(0x10FFFE, 0x200000)]).ranges, ((0x10FFFE, 0x10FFFF),))
        self.assertEqual(CharSet([(-5, -1), (0x110000, 0x120000)]).ranges, ())

    def test_set_algebra(self) -> None:
        ab = CharSet.from_range("a", "b")
        bc = CharSet.from_range("b", "c")
        self.assertEqual(ab | bc, CharSet.from_range("a", "c"))
        self.assertEqual(ab & bc, CharSet.from_char("b"))
        self.assertEqual(ab & ~bc, CharSet.from_char("a"))
        self.assertEqual(bc & ~ab, CharSet.from_char("c"))
        self.assertEqual((ab | bc) & ~(ab & bc), CharSet.from_char("a") | CharSet.from_char("c"))
        self.assertEqual(~~ab, ab)
        self.assertTrue(ANY.is_full)
        self.assertTrue((DIGIT | NOT_DIGIT).is_full)
        self.assertEqual(DIGIT & NOT_DIGIT, CharSet())
        self.assertEqual(ANY & ~ANY, CharSet())
        self.assertEqual((ANY & ~ANY).ranges, ())
        self.assertEqual(~ANY, CharSet())
        self.assertEqual(~CharSet(), ANY)

    def test_ascii_shorthands(self) -> None:
        self.assertEqual(len(DIGIT), 10)
        self.assertEqual(len(WORD), 63)
        self.assertEqual(len(SPACE), 6)
        for ch in "09":
            self.assertIn(ch, DIGIT)
        for ch in "aZ_09":
            self.assertIn(ch, WORD)
        for ch in " \t\n\r\v\f":
            self.assertIn(ch, SPACE)
        self.assertNotIn("é", WORD)
        self.assertNotIn("é", DIGIT)
        self.assertTrue(NOT_DIGIT | DIGIT == ANY)
        self.assertTrue(NOT_WORD | WORD == ANY)
        self.assertTrue(NOT_SPACE | SPACE == ANY)
        self.assertEqual(ANY & ~DIGIT, NOT_DIGIT)

    def test_hashable_and_equal(self) -> None:
        a = CharSet.from_range("a", "c")
        b = CharSet.from_range("a", "c")
        self.assertEqual(a, b)
        self.assertEqual(hash(a), hash(b))
        self.assertEqual(len({a, b}), 1)
        self.assertNotEqual(a, "abc")
        self.assertIn("CharSet", repr(a))

    def test_format_labels(self) -> None:
        cases = [
            (CharSet.from_char("a"), "a"),
            (CharSet.from_char("a") | CharSet.from_char("b"), "[ab]"),
            (CharSet.from_range("a", "z"), "[a-z]"),
            (CharSet.from_char("a") | CharSet.from_char("c") | CharSet.from_char("b"), "[a-c]"),
            (DIGIT, r"\d"),
            (NOT_DIGIT, r"\D"),
            (WORD, r"\w"),
            (NOT_WORD, r"\W"),
            (SPACE, r"\s"),
            (NOT_SPACE, r"\S"),
            (ANY, "."),
            (~CharSet.from_char("a"), "[^a]"),
            (CharSet.from_char("\n"), r"\n"),
            (CharSet.from_char("\t"), r"\t"),
            (CharSet.from_char(" "), "␣"),
            (CharSet.from_char("🙂"), r"\U0001f642"),
            (DIGIT | CharSet.from_char("."), "[.0-9]"),
            (CharSet(), "∅"),
        ]
        for charset, expected in cases:
            with self.subTest(charset=charset):
                self.assertEqual(format_label(charset), expected)


if __name__ == "__main__":
    unittest.main()
