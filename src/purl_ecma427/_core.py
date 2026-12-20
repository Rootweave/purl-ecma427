"""Parsing, building and validating Package URLs (ECMA-427, 2nd edition)."""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from types import MappingProxyType

from . import _casing
from ._types import TYPES

__all__ = ["PackageURL", "PurlError", "build", "canonicalize", "is_registered_type", "is_valid", "parse"]


class PurlError(ValueError):
    """Raised for a string or components that do not form a valid PURL."""


# ECMA-427 5.2/5.4: characters that are never percent-encoded. The colon is
# kept unencoded wherever it appears (5.4).
_UNENCODED = frozenset(b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789.-_~:")
_TYPE_RE = re.compile(r"[A-Za-z][A-Za-z0-9.\-]*")
# 5.6.6: a key is lowercase ASCII letters and digits, '.', '-' and '_', starting with a letter.
_KEY_RE = re.compile(r"[a-z][a-z0-9.\-_]*")
_PERCENT_RE = re.compile(r"%(?![0-9A-Fa-f]{2})")


def _encode(text: str) -> str:
    # Components are checked to be valid Unicode text before a PackageURL exists.
    return "".join(chr(byte) if byte in _UNENCODED else f"%{byte:02X}" for byte in text.encode("utf-8"))


def _decode(text: str, what: str) -> str:
    if not _is_unicode(text):
        raise PurlError(f"{what} is not valid Unicode text: {text!r}")
    if _PERCENT_RE.search(text):
        raise PurlError(f"invalid percent-encoding in {what}: {text!r}")
    out = bytearray()
    i = 0
    while i < len(text):
        char = text[i]
        if char == "%":
            out.append(int(text[i + 1 : i + 3], 16))
            i += 3
        else:
            out += char.encode("utf-8")
            i += 1
    try:
        return out.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise PurlError(f"{what} is not UTF-8 after percent-decoding: {text!r}") from exc


def _is_unicode(text: str) -> bool:
    try:
        text.encode("utf-8")
    except UnicodeEncodeError:
        return False
    return True


def _lower(text: str) -> str:
    """Unicode 16.0 lowercase, as ECMA-427 5.5 asks, whatever the Python runtime's Unicode version."""
    return _casing.lower(text)


def _ascii_lower(text: str) -> str:
    """Lowercase A-Z only: for the scheme, the type and qualifier keys, which are ASCII by definition."""
    return text.translate(_ASCII_LOWER)


_ASCII_LOWER = str.maketrans("ABCDEFGHIJKLMNOPQRSTUVWXYZ", "abcdefghijklmnopqrstuvwxyz")


def _ecma_pattern(pattern: str) -> re.Pattern[str]:
    """Compile a type definition pattern (ECMA-262 dialect) with Python's re.

    re.ASCII gives \\d and \\w their ECMA-262 meaning; '$' outside a character
    class becomes \\Z, because Python's '$' also matches before a final newline.
    """
    out = []
    i = 0
    in_class = False
    while i < len(pattern):
        char = pattern[i]
        if char == "\\":
            out.append(pattern[i : i + 2])
            i += 2
            continue
        if char == "[":
            in_class = True
        elif char == "]":
            in_class = False
        elif char == "$" and not in_class:
            char = r"\Z"
        out.append(char)
        i += 1
    return re.compile("".join(out), re.ASCII)


# Types whose name is a path ("repository name with owner"): only the first
# segment after the type is the namespace (the git host), the rest is the name.
_PATH_NAME_TYPES = frozenset({"git"})


# Normalization rules that type definitions state in prose.
def _pypi_name(name: str) -> str:
    # PEP 503: lowercase, runs of '-', '_' and '.' become a single '-'.
    return re.sub(r"[-_.]+", "-", _lower(name))


_PROSE_NAME_RULES = {
    "pypi": _pypi_name,
}


def _check_type_specific(type_: str, namespace_segments: list[str], name: str, qualifiers: dict[str, str]) -> str:
    """Rules that type definitions state in prose. Returns the (possibly normalized) name.

    May normalize ``namespace_segments`` in place.
    """
    if type_ == "cpan":
        # "When present, it represents the CPAN author/publisher ID (CPANID) and shall be uppercase."
        namespace_segments[:] = [_casing.upper(segment) for segment in namespace_segments]
    if type_ == "cpan" and "::" in name:
        # "A distribution name shall not contain the string '::'" (a module name is not a distribution).
        raise PurlError(f"a cpan name is a distribution name and cannot contain '::': {name!r}")
    if type_ == "swift" and len(namespace_segments) < 2:
        # "The namespace is source host and user/organization and is required."
        raise PurlError("a swift namespace is the source host and the user or organization")
    if type_ == "mlflow" and _is_databricks(qualifiers.get("repository_url", "")):
        # Databricks model names are case insensitive and lowercased; others are kept as-is.
        name = _lower(name)
    return name


_DATABRICKS_DOMAINS = ("databricks.com", "azuredatabricks.net")


def _url_host(url: str) -> str:
    """The host of a URL, lowercased (ASCII), without userinfo, port or trailing dot.

    Deliberately simple and identical in the JavaScript port: no IDNA, no
    percent-decoding. A URL without "://" is read as starting with its host.
    """
    rest = url.split("://", 1)[1] if "://" in url else url
    authority = re.split(r"[/?#]", rest, maxsplit=1)[0]
    host = authority.rpartition("@")[2]
    host = re.sub(r":[0-9]*\Z", "", host)
    return _ascii_lower(host).rstrip(".")


def _is_databricks(url: str) -> bool:
    host = _url_host(url)
    return any(host == domain or host.endswith("." + domain) for domain in _DATABRICKS_DOMAINS)


@dataclass(frozen=True, repr=False)
class PackageURL:
    """A Package URL, normalized as ECMA-427 and its type definition require.

    Create one with :func:`parse`, :func:`build`, or the constructor (which
    works like :func:`build` in strict mode); all of them validate and
    normalize, so ``str(purl)`` is always the canonical string.
    ``qualifiers`` is a read-only mapping of keys to decoded values.
    """

    type: str
    name: str
    namespace: str | None = None
    version: str | None = None
    qualifiers: Mapping[str, str] = field(default_factory=lambda: MappingProxyType({}), hash=False)
    subpath: str | None = None

    def __post_init__(self) -> None:
        normalized = build(
            self.type, self.name, self.namespace, self.version, dict(self.qualifiers or {}), self.subpath
        )
        for attribute in ("type", "name", "namespace", "version", "qualifiers", "subpath"):
            object.__setattr__(self, attribute, getattr(normalized, attribute))

    def __repr__(self) -> str:
        return f"PackageURL({str(self)!r})"

    def __str__(self) -> str:
        parts = ["pkg:", self.type, "/"]
        if self.namespace:
            parts.append("/".join(_encode(segment) for segment in self.namespace.split("/")))
            parts.append("/")
        parts.append(
            "/".join(_encode(segment) for segment in self.name.split("/"))
            if self.type in _PATH_NAME_TYPES
            else _encode(self.name)
        )
        if self.version:
            parts.append("@" + _encode(self.version))
        if self.qualifiers:
            parts.append("?" + "&".join(f"{key}={_encode(value)}" for key, value in sorted(self.qualifiers.items())))
        if self.subpath:
            parts.append("#" + "/".join(_encode(segment) for segment in self.subpath.split("/")))
        return "".join(parts)

    @property
    def type_is_registered(self) -> bool:
        """True if the type has a registered type definition (see :func:`is_registered_type`)."""
        return self.type in TYPES

    def to_dict(self) -> dict[str, object]:
        """The decoded components, as in the ECMA-427 test suite."""
        return {
            "type": self.type,
            "namespace": self.namespace,
            "name": self.name,
            "version": self.version,
            "qualifiers": dict(self.qualifiers) or None,
            "subpath": self.subpath,
        }


def _clean_segments(segments: list[str], what: str, *, drop_dots: bool) -> list[str]:
    out = []
    for segment in segments:
        if segment == "" or (drop_dots and segment in (".", "..")):
            continue
        if "/" in segment:
            raise PurlError(f"{what} segment contains '/': {segment!r}")
        out.append(segment)
    return out


def _finish(
    type_: str,
    namespace_segments: list[str],
    name: str,
    version: str | None,
    qualifiers: dict[str, str],
    subpath_segments: list[str],
) -> PackageURL:
    """Validate decoded components against ECMA-427 and the type definition, and normalize them."""
    if not _TYPE_RE.fullmatch(type_):
        raise PurlError(f"invalid type {type_!r}")
    type_ = _ascii_lower(type_)
    # 5.6.4: leading and trailing slashes of a name are not significant.
    name = name.strip("/")
    if not name:
        raise PurlError("a name is required")
    if type_ in _PATH_NAME_TYPES:
        # The name is a path: namespace segments after the host belong to it,
        # and empty segments are dropped as in any path.
        path = [segment for segment in [*namespace_segments[1:], *name.split("/")] if segment]
        name = "/".join(path)
        namespace_segments = namespace_segments[:1]
    rules = TYPES.get(type_)
    for text in (*namespace_segments, name, version or "", *qualifiers.values(), *subpath_segments):
        if not _is_unicode(text):
            raise PurlError(f"not valid Unicode text: {text!r}")
    for key in qualifiers:
        if not _KEY_RE.fullmatch(key):
            raise PurlError(f"invalid qualifier key {key!r}")
    if rules is not None:
        if rules["namespace"]["lowercase"]:
            namespace_segments = [_lower(segment) for segment in namespace_segments]
        if rules["name"]["lowercase"]:
            name = _lower(name)
        if version is not None and rules["version"]["lowercase"]:
            version = _lower(version)
        if rules["subpath"]["lowercase"]:
            subpath_segments = [_lower(segment) for segment in subpath_segments]
        prose = _PROSE_NAME_RULES.get(type_)
        if prose is not None:
            name = prose(name)
        name = _check_type_specific(type_, namespace_segments, name, qualifiers)
        requirement = rules["namespace"]["requirement"]
        if requirement == "required" and not namespace_segments:
            raise PurlError(f"type {type_!r} requires a namespace")
        if requirement == "prohibited" and namespace_segments:
            raise PurlError(f"type {type_!r} does not allow a namespace")
        if rules["version"]["requirement"] == "required" and not version:
            raise PurlError(f"type {type_!r} requires a version")
        if rules["version"]["requirement"] == "prohibited" and version:
            raise PurlError(f"type {type_!r} does not allow a version")
        for component, value in (("name", name), ("version", version)):
            pattern = rules[component]["permitted"]
            # JSON Schema "pattern" semantics: an unanchored ECMA-262 search, so \d means ASCII digits.
            if value is not None and pattern is not None and _ecma_pattern(pattern).search(value) is None:
                raise PurlError(f"{component} {value!r} is not permitted for type {type_!r}")
        for key in rules["required_qualifiers"]:
            if key not in qualifiers:
                raise PurlError(f"type {type_!r} requires the qualifier {key!r}")
    return _make(
        type_,
        name,
        "/".join(namespace_segments) or None,
        version or None,
        MappingProxyType(dict(sorted(qualifiers.items()))),
        "/".join(subpath_segments) or None,
    )


def _make(
    type_: str,
    name: str,
    namespace: str | None,
    version: str | None,
    qualifiers: Mapping[str, str],
    subpath: str | None,
) -> PackageURL:
    """Create a PackageURL from components that are already validated and normalized."""
    purl = object.__new__(PackageURL)
    for attribute, value in (
        ("type", type_),
        ("name", name),
        ("namespace", namespace),
        ("version", version),
        ("qualifiers", qualifiers),
        ("subpath", subpath),
    ):
        object.__setattr__(purl, attribute, value)
    return purl


def parse(purl: str, *, strict: bool = True) -> PackageURL:
    """Parse a PURL string, following "How to parse a PURL" of ECMA-427.

    Raises :class:`PurlError` if it is not a valid PURL, including when it
    breaks a rule of its registered type definition. The result is
    normalized: ``str()`` gives the canonical form.

    With ``strict=False``, qualifier keys in upper or mixed case are
    lowercased instead of rejected (the remediation the test suite's
    "recommended" group describes).
    """
    if not isinstance(purl, str):
        raise TypeError(f"expected str, not {type(purl).__name__}")
    remainder, hash_sign, subpath_raw = purl.rpartition("#")
    if not hash_sign:
        remainder, subpath_raw = purl, ""
    subpath_segments = _clean_segments(
        [_decode(segment, "subpath") for segment in subpath_raw.split("/")], "subpath", drop_dots=True
    )
    head, question, qualifiers_raw = remainder.rpartition("?")
    if question:
        remainder = head
    else:
        qualifiers_raw = ""
    qualifiers: dict[str, str] = {}
    if qualifiers_raw:
        for pair in qualifiers_raw.split("&"):
            key, equals, value_raw = pair.partition("=")
            if not equals:
                raise PurlError(f"qualifier without '=': {pair!r}")
            if not strict:
                key = _ascii_lower(key)
            value = _decode(value_raw, f"qualifier {key!r}")
            # 5.6.6: a pair with an empty value is the same as no pair, so it
            # is discarded before keys are checked for uniqueness.
            if not value:
                continue
            if key in qualifiers:
                raise PurlError(f"qualifier {key!r} appears more than once")
            qualifiers[key] = value
    scheme, colon, remainder = remainder.partition(":")
    if not colon or _ascii_lower(scheme) != "pkg":
        raise PurlError(f"a PURL starts with 'pkg:': {purl!r}")
    remainder = remainder.lstrip("/")
    type_, slash, remainder = remainder.partition("/")
    if not slash:
        raise PurlError(f"a PURL needs a type and a name: {purl!r}")
    # The version follows the last '@' after the last '/': an '@' before it
    # belongs to the namespace, such as an unencoded npm scope ("@babel/core").
    last_slash = remainder.rstrip("/").rfind("/")
    at = remainder.rfind("@")
    version = None
    if at > last_slash:
        # An empty version ("pkg:x/y@") is the same as no version.
        version = _decode(remainder[at + 1 :], "version") or None
        remainder = remainder[:at]
    remainder = remainder.rstrip("/")
    head, slash, name_raw = remainder.rpartition("/")
    name = _decode(name_raw, "name")
    namespace_segments = _clean_segments(
        [_decode(segment, "namespace") for segment in head.split("/")] if slash else [], "namespace", drop_dots=False
    )
    return _finish(type_, namespace_segments, name, version, qualifiers, subpath_segments)


def build(
    type: str,
    name: str,
    namespace: str | None = None,
    version: str | None = None,
    qualifiers: Mapping[str, str] | None = None,
    subpath: str | None = None,
    *,
    strict: bool = True,
) -> PackageURL:
    """Build a PURL from decoded components, following "How to build a PURL".

    Values are given decoded (``namespace="@angular"``, not ``"%40angular"``).
    Raises :class:`PurlError` for components that do not form a valid PURL,
    including a missing type or name. ``strict`` works as in :func:`parse`.
    """
    for label, value in (("type", type), ("name", name)):
        if value is None or value == "":
            raise PurlError(f"a {label} is required")
        if not isinstance(value, str):
            raise TypeError(f"{label} must be a str")
    namespace_segments = (
        _clean_segments(namespace.strip("/").split("/"), "namespace", drop_dots=False) if namespace else []
    )
    clean_qualifiers: dict[str, str] = {}
    for key, value in (qualifiers or {}).items():
        if not isinstance(key, str) or not isinstance(value, str):
            raise TypeError("qualifier keys and values must be str")
        if not strict:
            key = _ascii_lower(key)
        if not value:
            continue
        if key in clean_qualifiers:
            raise PurlError(f"qualifier {key!r} appears more than once")
        clean_qualifiers[key] = value
    subpath_segments = _clean_segments(subpath.split("/"), "subpath", drop_dots=True) if subpath else []
    return _finish(type, namespace_segments, name, version or None, clean_qualifiers, subpath_segments)


def is_registered_type(type: str) -> bool:
    """True if ``type`` has a registered PURL type definition (case-insensitive).

    ECMA-427 5.7: a PURL of an unregistered type is valid if it follows the
    generic rules, and implementations should report that the type is not
    registered. This library does not warn by itself; call this to decide.
    """
    return _ascii_lower(type) in TYPES


def canonicalize(purl: str, *, strict: bool = True) -> str:
    """Return the canonical form of a PURL string; raise :class:`PurlError` if invalid."""
    return str(parse(purl, strict=strict))


def is_valid(purl: str, *, strict: bool = True) -> bool:
    """True if ``purl`` is a valid PURL."""
    try:
        parse(purl, strict=strict)
    except PurlError:
        return False
    return True
