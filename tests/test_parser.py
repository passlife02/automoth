from __future__ import annotations

import unittest

from automoth.charset import ANY, DIGIT, CharSet
from automoth.parser import (
    MAX_DEPTH,
    MAX_REPEAT,
    Alt,
    Chars,
    Concat,
    Empty,
    Opt,
    Plus,
    RegexError,
    Star,
    parse,
)


class ParserTests(unittest.TestCase):
    def test_empty_and_literals(self) -> None:
        self.assertEqual(parse(""), Empty())
        node = parse("a")
        self.assertIsInstance(node, Chars)
        self.assertEqual(node.charset, CharSet.from_char("a"))
        self.assertEqual(parse("."), Chars(ANY))
        self.assertEqual(parse(r"\."), Chars(CharSet.from_char(".")))
        self.assertEqual(parse(r"\-"), Chars(CharSet.from_char("-")))
        self.assertEqual(parse("🙂"), Chars(CharSet.from_char("🙂")))

    def test_precedence_and_groups(self) -> None:
        node = parse("ab|c")
        self.assertIsInstance(node, Alt)
        self.assertIsInstance(node.options[0], Concat)
        self.assertEqual(len(node.options), 2)
        node = parse("a(b|c)*")
        self.assertIsInstance(node, Concat)
        self.assertEqual(len(node.parts), 2)
        self.assertIsInstance(node.parts[1], Star)
        self.assertIsInstance(node.parts[1].child, Alt)
        self.assertEqual(parse("(?:ab)"), parse("(ab)"))
        self.assertEqual(parse("()"), Empty())
        self.assertEqual(parse("a|"), Alt((Chars(CharSet.from_char("a")), Empty())))
        self.assertEqual(parse("|a"), Alt((Empty(), Chars(CharSet.from_char("a")))))
        self.assertEqual(parse("a||b").options[1], Empty())

    def test_quantifiers(self) -> None:
        a = Chars(CharSet.from_char("a"))
        self.assertIsInstance(parse("a*"), Star)
        self.assertIsInstance(parse("a+"), Plus)
        self.assertIsInstance(parse("a?"), Opt)
        self.assertEqual(parse("a*?"), Star(a))
        self.assertEqual(parse("a+?"), Plus(a))
        self.assertEqual(parse("a??"), Opt(a))
        self.assertEqual(parse("a{0}"), Empty())
        self.assertEqual(parse("a{1}"), a)
        self.assertEqual(parse("a{2}"), Concat((a, a)))
        self.assertEqual(parse("a{0,}"), Star(a))
        self.assertEqual(parse("a{1,}"), Plus(a))
        self.assertEqual(parse("a{0,1}"), Opt(a))
        self.assertEqual(parse("a{2,}"), Concat((a, a, Star(a))))
        self.assertEqual(parse("a{2,3}"), Concat((a, a, Opt(a))))
        self.assertEqual(parse("a{12}").parts.__len__(), MAX_REPEAT)

    def test_escape_sequences(self) -> None:
        self.assertEqual(parse(r"\d"), Chars(DIGIT))
        self.assertEqual(parse(r"\n\t\r\f\v").parts, tuple(Chars(CharSet.from_char(c)) for c in "\n\t\r\f\v"))
        self.assertEqual(parse(r"\x41"), Chars(CharSet.from_char("A")))
        self.assertEqual(parse(r"\u4e2d"), Chars(CharSet.from_char("中")))
        self.assertEqual(parse(r"\U0001F642"), Chars(CharSet.from_char("🙂")))
        self.assertEqual(parse(r"\\"), Chars(CharSet.from_char("\\")))
        self.assertEqual(parse(r"\("), Chars(CharSet.from_char("(")))

    def test_character_classes(self) -> None:
        self.assertEqual(parse("[abc]").charset, CharSet.from_range("a", "c"))
        self.assertEqual(parse("[a-cx-z]").charset, CharSet.from_range("a", "c") | CharSet.from_range("x", "z"))
        self.assertEqual(parse("[^a]").charset, ~CharSet.from_char("a"))
        self.assertEqual(parse(r"[\]]").charset, CharSet.from_char("]"))
        self.assertEqual(parse("[a-]").charset, CharSet.from_char("a") | CharSet.from_char("-"))
        self.assertEqual(parse("[-a]").charset, CharSet.from_char("a") | CharSet.from_char("-"))
        self.assertEqual(parse(r"[\dA-Fx-]").charset, DIGIT | CharSet.from_range("A", "F") | CharSet.from_char("x") | CharSet.from_char("-"))
        self.assertEqual(parse(r"[\x41-\x43]").charset, CharSet.from_range("A", "C"))
        self.assertTrue(parse("[^a]").charset.contains("🙂"))

    def test_regex_error_positions_and_messages(self) -> None:
        cases = [
            ("(", 0, "缺少右括号"),
            ("(ab", 0, "缺少右括号"),
            (")", 0, "多余的右括号"),
            ("a)", 1, "多余的右括号"),
            ("*", 0, "前面没有可重复的内容"),
            ("+a", 0, "前面没有可重复的内容"),
            ("a**", 2, "连续量词"),
            ("a{2}{3}", 4, "连续量词"),
            ("a{13}", 1, "上限是 12"),
            ("a{2,13}", 1, "上限是 12"),
            ("a{3,2}", 1, "不能大于"),
            ("a{}", 1, "不合法"),
            ("a{,2}", 1, "不合法"),
            ("a{2", 1, "缺少右花括号"),
            ("^a", 0, "不支持锚点"),
            ("a$", 1, "不支持锚点"),
            ("(?=a)", 0, "不支持的扩展分组"),
            ("(?P<n>a)", 0, "不支持的扩展分组"),
            (r"\q", 0, r"不支持"),
            (r"\x4", 0, "需要 2 位十六进制"),
            (r"\u12", 0, "需要 4 位十六进制"),
            (r"\U00110000", 0, "超出了 Unicode 上限"),
            ("\\", 0, "缺少字符"),
            ("[]", 1, "字符类不能为空"),
            ("[a", 0, "缺少右方括号"),
            ("[z-a]", 2, "顺序颠倒"),
            (r"[a-\d]", 2, "端点必须是单个字符"),
            (r"[\d-a]", 3, "端点必须是单个字符"),
            ("a|*", 2, "前面没有可重复的内容"),
        ]
        for pattern, pos, needle in cases:
            with self.subTest(pattern=pattern):
                with self.assertRaises(RegexError) as ctx:
                    parse(pattern)
                exc = ctx.exception
                self.assertEqual(exc.pos, pos)
                self.assertIn(needle, exc.message)
                self.assertIn(f"第 {pos + 1} 列", str(exc))
                self.assertIsInstance(exc, ValueError)

    def test_nesting_limit(self) -> None:
        self.assertIsInstance(parse("(" * MAX_DEPTH + "a" + ")" * MAX_DEPTH), Chars)
        with self.assertRaises(RegexError) as ctx:
            parse("(" * (MAX_DEPTH + 1) + "a" + ")" * (MAX_DEPTH + 1))
        self.assertIn("嵌套太深", str(ctx.exception))
        self.assertEqual(ctx.exception.pos, MAX_DEPTH)

    def test_non_string_pattern_is_rejected(self) -> None:
        with self.assertRaises(TypeError):
            parse(None)  # type: ignore[arg-type]


if __name__ == "__main__":
    unittest.main()
