"""Character sets over Unicode scalar values.

Everything in the engine is code-point based: a :class:`CharSet` is a sorted
tuple of inclusive, merged intervals.  The label formatter is for humans (and
for the workbench), not a parser round-trip: spaces are shown as ``␣``.
"""

from __future__ import annotations

from typing import Iterable, Iterator, Union

MAX_CP = 0x10FFFF


class CharSet:
    """Immutable set of code points stored as inclusive intervals."""

    __slots__ = ("ranges",)

    ranges: tuple[tuple[int, int], ...]

    def __init__(self, ranges: Iterable[tuple[int, int]] = ()) -> None:
        cleaned: list[tuple[int, int]] = []
        for lo, hi in ranges:
            lo = max(0, int(lo))
            hi = min(MAX_CP, int(hi))
            if lo <= hi:
                cleaned.append((lo, hi))
        cleaned.sort()
        merged: list[tuple[int, int]] = []
        for lo, hi in cleaned:
            if merged and lo <= merged[-1][1] + 1:
                if hi > merged[-1][1]:
                    merged[-1] = (merged[-1][0], hi)
            else:
                merged.append((lo, hi))
        self.ranges = tuple(merged)

    # ------------------------------------------------------------------ builders
    @classmethod
    def from_char(cls, ch: Union[str, int]) -> "CharSet":
        cp = ord(ch) if isinstance(ch, str) else int(ch)
        if not 0 <= cp <= MAX_CP:
            raise ValueError(f"code point out of range: {cp!r}")
        return cls([(cp, cp)])

    @classmethod
    def from_range(cls, lo: Union[str, int], hi: Union[str, int]) -> "CharSet":
        a = ord(lo) if isinstance(lo, str) else int(lo)
        b = ord(hi) if isinstance(hi, str) else int(hi)
        if a > b:
            raise ValueError("range start is greater than range end")
        return cls([(a, b)])

    # ------------------------------------------------------------------ set algebra
    def __or__(self, other: "CharSet") -> "CharSet":
        return CharSet(self.ranges + other.ranges)

    def __and__(self, other: "CharSet") -> "CharSet":
        out: list[tuple[int, int]] = []
        i = j = 0
        a, b = self.ranges, other.ranges
        while i < len(a) and j < len(b):
            lo = max(a[i][0], b[j][0])
            hi = min(a[i][1], b[j][1])
            if lo <= hi:
                out.append((lo, hi))
            if a[i][1] < b[j][1]:
                i += 1
            else:
                j += 1
        return CharSet(out)

    def __invert__(self) -> "CharSet":
        out: list[tuple[int, int]] = []
        cursor = 0
        for lo, hi in self.ranges:
            if cursor < lo:
                out.append((cursor, lo - 1))
            cursor = hi + 1
        if cursor <= MAX_CP:
            out.append((cursor, MAX_CP))
        return CharSet(out)

    def __eq__(self, other: object) -> bool:
        return isinstance(other, CharSet) and self.ranges == other.ranges

    def __hash__(self) -> int:
        return hash(self.ranges)

    def __repr__(self) -> str:
        return f"CharSet({list(self.ranges)!r})"

    # ------------------------------------------------------------------ queries
    def contains(self, ch: Union[str, int]) -> bool:
        cp = ord(ch) if isinstance(ch, str) else int(ch)
        lo_i, hi_i = 0, len(self.ranges) - 1
        while lo_i <= hi_i:
            mid = (lo_i + hi_i) // 2
            lo, hi = self.ranges[mid]
            if cp < lo:
                hi_i = mid - 1
            elif cp > hi:
                lo_i = mid + 1
            else:
                return True
        return False

    def __contains__(self, ch: object) -> bool:
        if isinstance(ch, str):
            if len(ch) != 1:
                return False
            return self.contains(ord(ch))
        if isinstance(ch, int):
            return self.contains(ch)
        return False

    def __iter__(self) -> Iterator[int]:
        for lo, hi in self.ranges:
            yield from range(lo, hi + 1)

    def __len__(self) -> int:
        return sum(hi - lo + 1 for lo, hi in self.ranges)

    def __bool__(self) -> bool:
        return bool(self.ranges)

    @property
    def is_empty(self) -> bool:
        return not self.ranges

    @property
    def is_full(self) -> bool:
        return self.ranges == ((0, MAX_CP),)

    @property
    def minimum(self) -> int:
        if not self.ranges:
            raise ValueError("empty character set has no minimum")
        return self.ranges[0][0]

    def to_json(self) -> list[list[int]]:
        return [[lo, hi] for lo, hi in self.ranges]


# ---------------------------------------------------------------------- constants
DIGIT = CharSet.from_range("0", "9")
UPPER = CharSet.from_range("A", "Z")
LOWER = CharSet.from_range("a", "z")
WORD = DIGIT | UPPER | LOWER | CharSet.from_char("_")
SPACE = CharSet([(0x20, 0x20), (0x09, 0x0D)])  # space, tab, LF, VT, FF, CR
ANY = CharSet.from_range(0, MAX_CP)
NOT_DIGIT = ~DIGIT
NOT_WORD = ~WORD
NOT_SPACE = ~SPACE

_SHORT_LABELS = (
    (DIGIT, r"\d"),
    (NOT_DIGIT, r"\D"),
    (WORD, r"\w"),
    (NOT_WORD, r"\W"),
    (SPACE, r"\s"),
    (NOT_SPACE, r"\S"),
)

_OUT_SPECIAL = set("\\.^$*+?()[]{}|")
_CLASS_SPECIAL = set("\\]^[-")
_CONTROL_NAMES = {"\n": r"\n", "\t": r"\t", "\r": r"\r", "\f": r"\f", "\v": r"\v"}


def _display_char(ch: str, in_class: bool) -> str:
    if ch == " ":
        return "␣"
    if ch in _CONTROL_NAMES:
        return _CONTROL_NAMES[ch]
    cp = ord(ch)
    if cp < 0x20 or 0x7F <= cp < 0xA0:
        return f"\\x{cp:02x}"
    if cp > 0xFFFF:
        return f"\\U{cp:08x}"
    if in_class:
        if ch in _CLASS_SPECIAL:
            return "\\" + ch
        return ch
    if ch in _OUT_SPECIAL:
        return "\\" + ch
    return ch


def _class_body(ranges: tuple[tuple[int, int], ...]) -> str:
    parts: list[str] = []
    for lo, hi in ranges:
        if lo == hi:
            parts.append(_display_char(chr(lo), in_class=True))
        elif hi == lo + 1:
            parts.append(_display_char(chr(lo), in_class=True))
            parts.append(_display_char(chr(hi), in_class=True))
        else:
            parts.append(_display_char(chr(lo), in_class=True) + "-" + _display_char(chr(hi), in_class=True))
    return "".join(parts)


def format_label(cs: CharSet) -> str:
    """Return a compact human-facing regex-like label for a character set."""

    if cs.is_full:
        return "."
    for known, label in _SHORT_LABELS:
        if cs == known:
            return label
    if cs.is_empty:
        return "∅"
    if len(cs.ranges) == 1 and cs.ranges[0][0] == cs.ranges[0][1]:
        return _display_char(chr(cs.ranges[0][0]), in_class=False)

    # A compact negated class reads much better than a sprawling positive one:
    # the complement of {a,b,c,d} becomes ``[^abcd]`` instead of a long range.
    comp = ~cs
    positive = "[" + _class_body(cs.ranges) + "]"
    negated = "[^" + _class_body(comp.ranges) + "]"
    if len(comp.ranges) <= 8 and len(negated) < len(positive):
        return negated
    return positive
