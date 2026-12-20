"""Property-based tests: invariants for every input."""

from __future__ import annotations

import re

from hypothesis import given, settings
from hypothesis import strategies as st

from purl_ecma427 import PurlError, build, parse
from purl_ecma427._types import TYPES

PERMITTED = re.compile(r"[A-Za-z0-9.\-_~%:/@?=&#]*")
ALPHABET = st.sampled_from(
    list("pkg:/@?#=&%2F40aAzZ09.-_~ ") + ["%20", "%C3%A4", "%FF", "ä", "€", "\x00", "pkg:pypi/", "pkg:npm/"]
)
STRINGS = st.one_of(st.text(), st.lists(ALPHABET, max_size=20).map("".join))
SEGMENT = st.text(min_size=1).filter(lambda s: "/" not in s and s not in (".", ".."))
KEYS = st.from_regex(r"[a-z][a-z0-9._-]{0,6}", fullmatch=True)
TYPE_NAMES = st.one_of(st.sampled_from(sorted(TYPES)), st.from_regex(r"x-[a-z0-9.-]{1,8}", fullmatch=True))


@settings(max_examples=3000)
@given(STRINGS, st.booleans())
def test_parse_raises_only_purl_error(text: str, strict: bool) -> None:
    try:
        purl = parse(text, strict=strict)
    except PurlError:
        return
    canonical = str(purl)
    assert PERMITTED.fullmatch(canonical)
    assert parse(canonical) == purl
    assert str(parse(canonical)) == canonical


@settings(max_examples=3000)
@given(STRINGS)
def test_lenient_accepts_what_strict_accepts(text: str) -> None:
    try:
        strict = parse(text)
    except PurlError:
        return
    assert parse(text, strict=False) == strict


@settings(max_examples=2000)
@given(
    TYPE_NAMES,
    SEGMENT,
    st.one_of(st.none(), st.lists(SEGMENT, min_size=1, max_size=3).map("/".join)),
    st.one_of(st.none(), st.text(min_size=1)),
    st.dictionaries(KEYS, st.text(min_size=1), max_size=3),
    st.one_of(st.none(), st.lists(SEGMENT, min_size=1, max_size=3).map("/".join)),
)
def test_build_round_trips(type_, name, namespace, version, qualifiers, subpath) -> None:
    try:
        purl = build(type_, name, namespace, version, qualifiers, subpath)
    except PurlError:
        return
    canonical = str(purl)
    assert PERMITTED.fullmatch(canonical)
    assert parse(canonical) == purl
    again = build(**{k: v for k, v in purl.to_dict().items()})
    assert again == purl
