"""A small, strict regular-expression parser.

Supported syntax is intentionally compact and fully documented in the README:
literals, ``.``, ``|``, ``(...)``, ``(?:...)``, ``* + ? {m} {m,} {m,n}``,
character classes (ranges and negation), the ASCII shorthands ``\\d \\w \\s``
(plus their negations) and hex escapes.  Matching is always against the whole
string; anchors are rejected with a helpful message instead of being silently
ignored.
"""

from __future__ import annotations

import re
import string
from dataclasses import dataclass
from typing import NoReturn, Union

from .charset import (
    ANY,
    DIGIT,
    MAX_CP,
    NOT_DIGIT,
    NOT_SPACE,
    NOT_WORD,
    SPACE,
    WORD,
    CharSet,
)

MAX_REPEAT = 12
MAX_DEPTH = 80


class RegexError(ValueError):
    """A syntax error with a zero-based character position in the pattern."""

    def __init__(self, message: str, pos: int) -> None:
        self.message = message
        self.pos = pos
        super().__init__(message)

    def __str__(self) -> str:
        return f"{self.message}（第 {self.pos + 1} 列）"


@dataclass(frozen=True)
class Empty:
    """The empty regular expression: accepts only the empty string."""


@dataclass(frozen=True)
class Chars:
    charset: CharSet


@dataclass(frozen=True)
class Concat:
    parts: tuple["Node", ...]


@dataclass(frozen=True)
class Alt:
    options: tuple["Node", ...]


@dataclass(frozen=True)
class Star:
    child: "Node"


@dataclass(frozen=True)
class Plus:
    child: "Node"


@dataclass(frozen=True)
class Opt:
    child: "Node"


Node = Union[Empty, Chars, Concat, Alt, Star, Plus, Opt]

_SHORTHANDS: dict[str, CharSet] = {
    "d": DIGIT,
    "D": NOT_DIGIT,
    "w": WORD,
    "W": NOT_WORD,
    "s": SPACE,
    "S": NOT_SPACE,
}
_CONTROL_ESCAPES = {"n": "\n", "t": "\t", "r": "\r", "f": "\f", "v": "\v"}
_HEX_DIGITS = set(string.hexdigits)


def _single_codepoint(charset: CharSet) -> int | None:
    if len(charset) == 1:
        return charset.minimum
    return None


def _concat(nodes: list[Node]) -> Node:
    kept = [n for n in nodes if not isinstance(n, Empty)]
    if not kept:
        return Empty()
    if len(kept) == 1:
        return kept[0]
    return Concat(tuple(kept))


class _Parser:
    def __init__(self, source: str) -> None:
        self.s = source
        self.i = 0
        self.depth = 0

    # ------------------------------------------------------------------ helpers
    def _peek(self) -> str:
        return self.s[self.i] if self.i < len(self.s) else ""

    def _error(self, message: str, pos: int | None = None) -> NoReturn:
        raise RegexError(message, self.i if pos is None else pos)

    # ------------------------------------------------------------------ grammar
    def parse(self) -> Node:
        node = self._parse_alt()
        if self.i < len(self.s):
            self._error('多余的右括号 ")"', self.i)
        return node

    def _parse_alt(self) -> Node:
        options = [self._parse_concat()]
        while self._peek() == "|":
            self.i += 1
            options.append(self._parse_concat())
        if len(options) == 1:
            return options[0]
        return Alt(tuple(options))

    def _parse_concat(self) -> Node:
        parts: list[Node] = []
        while self.i < len(self.s) and self.s[self.i] not in ")|":
            parts.append(self._parse_repeat())
        return _concat(parts)

    def _parse_repeat(self) -> Node:
        node = self._parse_atom()
        if self.i >= len(self.s):
            return node
        c = self.s[self.i]
        qpos = self.i
        if c in "*+?":
            self.i += 1
            if c == "*":
                node = Star(node)
            elif c == "+":
                node = Plus(node)
            else:
                node = Opt(node)
        elif c == "{":
            lo, hi = self._read_brace_quantifier()
            node = self._expand_repeat(node, lo, hi)
        else:
            return node
        if self._peek() == "?":  # lazy quantifier: same language, accepted and ignored
            self.i += 1
        if self._peek() and self._peek() in "*+?{":
            self._error("连续量词：请给要重复的部分加上括号", self.i)
        return node

    def _expand_repeat(self, node: Node, lo: int, hi: int | None) -> Node:
        if hi is None:
            if lo == 0:
                return Star(node)
            if lo == 1:
                return Plus(node)
            return _concat([node] * lo + [Star(node)])
        if hi == lo:
            return _concat([node] * lo)
        if lo == 0 and hi == 1:
            return Opt(node)
        return _concat([node] * lo + [Opt(node)] * (hi - lo))

    def _read_brace_quantifier(self) -> tuple[int, int | None]:
        qpos = self.i
        end = self.s.find("}", self.i)
        if end == -1:
            self._error('量词缺少右花括号 "}"', qpos)
        body = self.s[self.i + 1 : end]
        m = re.fullmatch(r"(\d+)(?:,(\d*))?", body)
        if not m:
            self._error(f'量词 "{{{body}}}" 不合法；请写成 {{m}}、{{m,}} 或 {{m,n}}', qpos)
        lo = int(m.group(1))
        if "," in body:
            hi = None if m.group(2) == "" else int(m.group(2))
        else:
            hi = lo
        if hi is not None and lo > hi:
            self._error("量词 {m,n} 中 m 不能大于 n", qpos)
        if lo > MAX_REPEAT or (hi is not None and hi > MAX_REPEAT):
            self._error(f"重复次数太大：上限是 {MAX_REPEAT}（可用 * 或 + 表示任意多次）", qpos)
        self.i = end + 1
        return lo, hi

    def _parse_atom(self) -> Node:
        if self.i >= len(self.s):
            self._error("这里需要一个字符或分组")
        c = self.s[self.i]
        if c in "*+?":
            self._error(f'量词 "{c}" 前面没有可重复的内容', self.i)
        if c == "{":
            self._error('量词 "{" 前面没有可重复的内容', self.i)
        if c == ".":
            self.i += 1
            return Chars(ANY)
        if c == "[":
            return Chars(self._parse_class())
        if c == "(":
            return self._parse_group()
        if c in "^$":
            self._error(f'不支持锚点 "{c}"：automoth 总是对整串进行匹配', self.i)
        if c == "\\":
            return Chars(self._parse_escape(in_class=False))
        self.i += 1
        return Chars(CharSet.from_char(c))

    def _parse_group(self) -> Node:
        open_pos = self.i
        self.i += 1
        if self._peek() == "?":
            if self.s.startswith("?:", self.i):
                self.i += 2
            else:
                self._error('不支持的扩展分组 "(?…)"：仅支持 (...) 与 (?:...)', open_pos)
        self.depth += 1
        if self.depth > MAX_DEPTH:
            self._error(f"分组嵌套太深：上限是 {MAX_DEPTH} 层", open_pos)
        node = self._parse_alt()
        self.depth -= 1
        if self._peek() != ")":
            self._error(f'缺少右括号 ")"（与第 {open_pos + 1} 列的 "(" 配对）', open_pos)
        self.i += 1
        return node

    def _parse_escape(self, in_class: bool) -> CharSet:
        back = self.i
        self.i += 1
        if self.i >= len(self.s):
            self._error('反斜杠 "\\" 后面缺少字符', back)
        c = self.s[self.i]
        self.i += 1
        if c in _SHORTHANDS:
            return _SHORTHANDS[c]
        if c in _CONTROL_ESCAPES:
            return CharSet.from_char(_CONTROL_ESCAPES[c])
        if c in "xuU":
            need = {"x": 2, "u": 4, "U": 8}[c]
            digits = self.s[self.i : self.i + need]
            if len(digits) < need or any(d not in _HEX_DIGITS for d in digits):
                self._error(f"\\{c} 后需要 {need} 位十六进制数", back)
            cp = int(digits, 16)
            if cp > MAX_CP:
                self._error("转义的码点超出了 Unicode 上限 10FFFF", back)
            self.i += need
            return CharSet.from_char(chr(cp))
        if c.isalnum():
            self._error(f'不支持的转义 "\\{c}"；支持 \\d \\w \\s 及其反集、\\xHH、\\uHHHH 和标点转义', back)
        return CharSet.from_char(c)

    def _parse_class(self) -> CharSet:
        open_pos = self.i
        self.i += 1
        negated = False
        if self._peek() == "^":
            negated = True
            self.i += 1
        if self._peek() == "]":
            self._error(r"字符类不能为空（字面量 ] 请写成 \]）", self.i)

        items: list[CharSet] = []
        closed = False
        while self.i < len(self.s):
            if self.s[self.i] == "]":
                self.i += 1
                closed = True
                break
            if self.s[self.i] == "\\":
                item = self._parse_escape(in_class=True)
            else:
                item = CharSet.from_char(self.s[self.i])
                self.i += 1
            if self._peek() == "-" and self.i + 1 < len(self.s) and self.s[self.i + 1] != "]":
                dash_pos = self.i
                self.i += 1
                if self._peek() == "\\":
                    right_set = self._parse_escape(in_class=True)
                else:
                    right_set = CharSet.from_char(self.s[self.i])
                    self.i += 1
                left_cp = _single_codepoint(item)
                right_cp = _single_codepoint(right_set)
                if left_cp is None or right_cp is None:
                    self._error("字符类范围的端点必须是单个字符", dash_pos)
                if left_cp > right_cp:
                    self._error("字符类范围顺序颠倒：起始字符大于结束字符", dash_pos)
                items.append(CharSet.from_range(left_cp, right_cp))
            else:
                items.append(item)

        if not closed:
            self._error('缺少右方括号 "]"', open_pos)
        result = CharSet()
        for item in items:
            result = result | item
        return ~result if negated else result


def parse(pattern: str) -> Node:
    """Parse ``pattern`` into an AST or raise :class:`RegexError`."""

    if not isinstance(pattern, str):
        raise TypeError("pattern must be a string")
    return _Parser(pattern).parse()
