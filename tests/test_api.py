from __future__ import annotations

import pytest

from purl_ecma427 import SPEC_COMMIT, PackageURL, PurlError, build, canonicalize, is_registered_type, is_valid, parse


def test_canonical_encoding() -> None:
    purl = build("generic", "a bä", version="1.0+build", qualifiers={"download_url": "https://x.org/a b?c=d&e#f"})
    assert str(purl) == ("pkg:generic/a%20b%C3%A4@1.0%2Bbuild?download_url=https:%2F%2Fx.org%2Fa%20b%3Fc%3Dd%26e%23f")
    assert parse(str(purl)) == purl


def test_colon_is_never_encoded() -> None:
    assert (
        str(build("deb", "attr", namespace="debian", version="1:2.4.47-2+b1")) == "pkg:deb/debian/attr@1:2.4.47-2%2Bb1"
    )


def test_scheme_slashes_and_case() -> None:
    assert canonicalize("PKG://PyPI/Requests@2.0") == "pkg:pypi/requests@2.0"
    assert canonicalize("pkg:///npm/foo") == "pkg:npm/foo"


@pytest.mark.parametrize(
    ("given", "expected"),
    [
        ("pkg:pypi/Django_Rest.Framework", "pkg:pypi/django-rest-framework"),
        ("pkg:pypi/a--b__c..d", "pkg:pypi/a-b-c-d"),
        ("pkg:npm/@babel/core@7.0.0", "pkg:npm/%40babel/core@7.0.0"),
        ("pkg:npm/%40babel/core@7.0.0", "pkg:npm/%40babel/core@7.0.0"),
        ("pkg:github/Package-URL/PURL-Spec", "pkg:github/package-url/purl-spec"),
        ("pkg:generic/x#a/./b/../c/", "pkg:generic/x#a/b/c"),
        ("pkg:generic/x?b=2&a=1&c=", "pkg:generic/x?a=1&b=2"),
        ("pkg:generic/x?checksum=sha1:aa,sha256:bb", "pkg:generic/x?checksum=sha1:aa%2Csha256:bb"),
        ("pkg:git/github.com/Owner/Repo@abc", "pkg:git/github.com/Owner/Repo@abc"),
        ("pkg:x-unregistered/Name@V", "pkg:x-unregistered/Name@V"),
        ("pkg:mlflow/Model@1?repository_url=https://dbc-1.cloud.databricks.com", None),
    ],
)
def test_normalization(given: str, expected: str | None) -> None:
    result = canonicalize(given)
    if expected is not None:
        assert result == expected
    else:
        assert result.startswith("pkg:mlflow/model@1?")


@pytest.mark.parametrize(
    "given",
    [
        "",
        "pkg",
        "pkg:",
        "pkg:pypi",
        "pkg:pypi/",
        "pkg:/pypi",
        "foo:pypi/x",
        "pkg:1pypi/x",
        "pkg:py_pi/x",
        "pkg:py%70i/x",
        "pkg:pypi/x%",
        "pkg:pypi/x%2",
        "pkg:pypi/x%zz",
        "pkg:pypi/%FF",
        "pkg:pypi/x?a",
        "pkg:pypi/x?a=1&a=2",
        "pkg:pypi/x?A=1",
        "pkg:pypi/x?1a=1",
        "pkg:pypi/x?a%20b=1",
        "pkg:pypi/ns/x",
        "pkg:maven/x",
        "pkg:julia/x",
        "pkg:chrome-extension/abc",
        "pkg:cpan/URI::PackageURL",
        "pkg:swift/github.com/x",
        "pkg:generic/x#a%2Fb",
        "pkg:generic/a%2Fb/x",
    ],
)
def test_invalid(given: str) -> None:
    with pytest.raises(PurlError):
        parse(given)
    assert not is_valid(given)


def test_lenient_keys() -> None:
    assert canonicalize("pkg:pypi/x?A=1", strict=False) == "pkg:pypi/x?a=1"
    with pytest.raises(PurlError):
        parse("pkg:pypi/x?A=1&a=2", strict=False)
    assert str(build("pypi", "x", qualifiers={"File_Name": "x.whl"}, strict=False)) == "pkg:pypi/x?file_name=x.whl"
    with pytest.raises(PurlError):
        build("pypi", "x", qualifiers={"File_Name": "x.whl"})


def test_build_arguments() -> None:
    for kwargs in ({"type": None, "name": "x"}, {"type": "pypi", "name": None}, {"type": "", "name": "x"}):
        with pytest.raises(PurlError):
            build(**kwargs)  # type: ignore[arg-type]
    with pytest.raises(TypeError):
        build(1, "x")  # type: ignore[arg-type]
    with pytest.raises(TypeError):
        build("pypi", "x", qualifiers={"a": 1})  # type: ignore[dict-item]
    with pytest.raises(TypeError):
        parse(None)  # type: ignore[arg-type]
    with pytest.raises(PurlError):
        build("pypi", "x", qualifiers={"a": "1", "A": "2"}, strict=False)
    assert str(build("generic", "x", namespace="/a//b/")) == "pkg:generic/a/b/x"
    with pytest.raises(PurlError):
        build("pypi", "\ud800")


def test_object_behaviour() -> None:
    purl = PackageURL(type="PyPI", name="Django", version="5.0", qualifiers={"file_name": "x.whl"})
    assert str(purl) == "pkg:pypi/django@5.0?file_name=x.whl"
    assert repr(purl) == "PackageURL('pkg:pypi/django@5.0?file_name=x.whl')"
    assert purl == parse("pkg:pypi/Django@5.0?file_name=x.whl")
    assert len({purl, parse(str(purl))}) == 1
    assert purl.to_dict() == {
        "type": "pypi",
        "namespace": None,
        "name": "django",
        "version": "5.0",
        "qualifiers": {"file_name": "x.whl"},
        "subpath": None,
    }
    with pytest.raises(TypeError):
        purl.qualifiers["x"] = "y"  # type: ignore[index]
    with pytest.raises(PurlError):
        PackageURL(type="julia", name="x")
    assert len(SPEC_COMMIT) == 40


def test_is_valid_and_empty_qualifier_values() -> None:
    assert is_valid("pkg:pypi/requests@2.0")
    assert str(build("pypi", "x", qualifiers={"a": "", "b": "1"})) == "pkg:pypi/x?b=1"


def test_version_requirements(monkeypatch: pytest.MonkeyPatch) -> None:
    # No registered type requires or prohibits a version today; the rules are
    # implemented for when one does.
    from purl_ecma427 import _core

    base = {"requirement": "optional", "lowercase": False, "permitted": None}
    for requirement, given, ok in (("required", None, False), ("required", "1", True), ("prohibited", "1", False)):
        rules = {
            "namespace": base,
            "name": base,
            "version": {**base, "requirement": requirement},
            "subpath": base,
            "required_qualifiers": [],
            "known_qualifiers": [],
        }
        monkeypatch.setitem(_core.TYPES, "x-test", rules)
        if ok:
            assert build("x-test", "n", version=given).version == given
        else:
            with pytest.raises(PurlError):
                build("x-test", "n", version=given)


def test_registered_types() -> None:
    assert is_registered_type("PyPI")
    assert not is_registered_type("x-unregistered")
    assert parse("pkg:npm/x").type_is_registered
    assert not parse("pkg:x-unregistered/x").type_is_registered


def test_permitted_patterns_use_ascii_classes() -> None:
    assert is_valid("pkg:chrome-extension/" + "a" * 32 + "@1.2")
    assert not is_valid("pkg:chrome-extension/" + "a" * 32 + "@\u0661.\u0662")


def test_mlflow_without_a_usable_url_and_type_errors() -> None:
    assert (
        canonicalize("pkg:mlflow/Model@1?repository_url=not%20a%20url")
        == "pkg:mlflow/Model@1?repository_url=not%20a%20url"
    )
    with pytest.raises(TypeError):
        is_valid(None)  # type: ignore[arg-type]


# Regression tests for the pre-release review (2026-12-20).


@pytest.mark.parametrize(
    "given", ["pkg:generic/\ud800", "pkg:generic/x#\ud800", "pkg:generic/x?a=\udfff", "pkg:\ud800/x"]
)
def test_lone_surrogates_are_purl_errors(given: str) -> None:
    with pytest.raises(PurlError):
        parse(given)
    assert not is_valid(given)


@pytest.mark.parametrize(
    ("url", "lowercased"),
    [
        ("http://[x", False),
        ("http://a%EF%BC%8Fb", False),
        ("https://notdatabricks.example.com/", False),
        ("https://databricks.com.evil.example/", False),
        ("adb-1.azuredatabricks.net/api", True),
        ("https://ADB-1.AzureDatabricks.NET/api", True),
        ("https://dbc-1.cloud.databricks.com", True),
        ("https://databricks.com/", True),
        ("https://user@x.databricks.com:443/a", True),
        ("https://x.databricks.com./", True),
    ],
)
def test_mlflow_repository_urls(url: str, lowercased: bool) -> None:
    purl = build("mlflow", "Model", qualifiers={"repository_url": url})
    assert purl.name == ("model" if lowercased else "Model")


@pytest.mark.parametrize(
    ("given", "expected"),
    [
        ("pkg:git/h/a%2F", "pkg:git/h/a"),
        ("pkg:generic/a%2F", "pkg:generic/a"),
        ("pkg:generic/%2Fa%2Fb%2F", "pkg:generic/a%2Fb"),
    ],
)
def test_name_slashes(given: str, expected: str) -> None:
    purl = parse(given)
    assert str(purl) == expected
    assert parse(str(purl)) == purl
    assert build(**purl.to_dict()) == purl


@pytest.mark.parametrize("given", ["pkg:git/h/%2F", "pkg:generic/%2F", "pkg:git/h//", "pkg:git/h/a/%2F/b"])
def test_names_of_only_slashes(given: str) -> None:
    with pytest.raises(PurlError):
        parse(given)


def test_git_build() -> None:
    assert str(build("git", "a//b", namespace="h")) == "pkg:git/h/a/b"
    with pytest.raises(PurlError):
        build("git", "/", namespace="h/a")


@pytest.mark.parametrize("suffix", ["%0A", "@1.2%0A", "@%D9%A1.%D9%A2"])
def test_patterns_follow_ecma_262(suffix: str) -> None:
    assert not is_valid("pkg:chrome-extension/" + "a" * 32 + suffix)


def test_otp_subpath_is_lowercase() -> None:
    assert canonicalize("pkg:otp/asn1#SRC/Asn1ct.erl") == "pkg:otp/asn1#src/asn1ct.erl"


def test_empty_values_are_discarded_before_duplicate_checks() -> None:
    for strict in (True, False):
        assert canonicalize("pkg:generic/x?a=1&A=", strict=strict) == "pkg:generic/x?a=1"
        assert canonicalize("pkg:generic/x?a=&a=b", strict=strict) == "pkg:generic/x?a=b"
        assert canonicalize("pkg:generic/x?a=b&a=", strict=strict) == "pkg:generic/x?a=b"
        assert str(build("generic", "x", qualifiers={"a": "1", "A": ""}, strict=strict)) == "pkg:generic/x?a=1"


def test_ascii_only_case_folding() -> None:
    kelvin = "K"
    with pytest.raises(PurlError):
        parse(f"pkg:generic/x?{kelvin}ey=v", strict=False)
    with pytest.raises(PurlError):
        parse(f"p{kelvin}g:generic/x")
    assert not is_registered_type(f"hac{kelvin}age")


def test_cpan_namespace_is_uppercase() -> None:
    assert canonicalize("pkg:cpan/drolsky/DateTime@1.55") == "pkg:cpan/DROLSKY/DateTime@1.55"


def test_empty_version_is_no_version() -> None:
    chrome = "pkg:chrome-extension/" + "a" * 32
    assert canonicalize(chrome + "@") == chrome
    assert canonicalize("pkg:pypi/x@") == "pkg:pypi/x"


# Case mapping is pinned to Unicode 16.0 (ECMA-427 5.5), whatever the runtime.
@pytest.mark.parametrize(
    ("given", "expected"),
    [
        ("pkg:pypi/%EA%9F%8E", "pkg:pypi/%EA%9F%8E"),  # U+A7CE: no lowercase in 16.0 (one in 17.0)
        ("pkg:pypi/%EA%9F%8C", "pkg:pypi/%EA%9F%8D"),  # U+A7CC -> U+A7CD, new in 16.0
        ("pkg:luarocks/%CA%95%CE%A3", "pkg:luarocks/%CA%95%CF%82"),  # final sigma after a cased letter
        ("pkg:luarocks/%CE%A3", "pkg:luarocks/%CF%83"),  # a lone capital sigma
        ("pkg:pypi/%C4%B0", "pkg:pypi/i%CC%87"),  # U+0130: full mapping "i" + U+0307
    ],
)
def test_unicode_16_lowercase(given: str, expected: str) -> None:
    assert canonicalize(given) == expected


def test_unicode_16_uppercase_and_version() -> None:
    from purl_ecma427 import UNICODE_VERSION

    assert UNICODE_VERSION == "16.0.0"
    assert canonicalize("pkg:cpan/%C6%9B/x") == "pkg:cpan/%EA%9F%9C/x"  # U+019B -> U+A7DC, new in 16.0
    assert canonicalize("pkg:cpan/stra%C3%9Fe/x") == "pkg:cpan/STRASSE/x"


def test_final_sigma_contexts() -> None:
    from purl_ecma427._casing import lower

    assert lower("Σ") == "σ"  # nothing before
    assert lower("AΣ") == "aς"  # cased before, end after
    assert lower("A'Σ'") == "a'ς'"  # case-ignorable on both sides
    assert lower("AΣB") == "aσb"  # cased after
    assert lower("1Σ") == "1σ"  # not cased before
    assert lower("'Σ") == "'σ"  # only case-ignorable before
