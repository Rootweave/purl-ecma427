"""Unicode 16.0 case mapping, as ECMA-427 5.5 requires, independent of the Python runtime."""

from __future__ import annotations

from bisect import bisect_right

from ._casing_data import CASE_IGNORABLE, CASED, LOWER, UNICODE_VERSION, UPPER

__all__ = ["UNICODE_VERSION", "lower", "upper"]

_CASED_STARTS = [start for start, _ in CASED]
_IGNORABLE_STARTS = [start for start, _ in CASE_IGNORABLE]
_CAPITAL_SIGMA = 0x03A3


def _in(ranges: tuple[tuple[int, int], ...], starts: list[int], cp: int) -> bool:
    index = bisect_right(starts, cp) - 1
    return index >= 0 and ranges[index][1] >= cp


def _is_cased(cp: int) -> bool:
    return _in(CASED, _CASED_STARTS, cp)


def _is_case_ignorable(cp: int) -> bool:
    return _in(CASE_IGNORABLE, _IGNORABLE_STARTS, cp)


def _final_sigma(text: str, index: int) -> bool:
    """The Final_Sigma condition of Unicode 3.13 (Table 3-17), as CPython implements it."""
    j = index - 1
    while j >= 0 and _is_case_ignorable(ord(text[j])):
        j -= 1
    if j < 0 or not _is_cased(ord(text[j])):
        return False
    j = index + 1
    while j < len(text) and _is_case_ignorable(ord(text[j])):
        j += 1
    return j == len(text) or not _is_cased(ord(text[j]))


def lower(text: str) -> str:
    """Full default lowercase mapping of Unicode 16.0 (culture-invariant), with Final_Sigma."""
    out = []
    for index, char in enumerate(text):
        cp = ord(char)
        if cp == _CAPITAL_SIGMA:
            out.append("ς" if _final_sigma(text, index) else "σ")
        else:
            out.append(LOWER.get(cp, char))
    return "".join(out)


def upper(text: str) -> str:
    """Full default uppercase mapping of Unicode 16.0 (culture-invariant)."""
    return "".join(UPPER.get(ord(char), char) for char in text)
