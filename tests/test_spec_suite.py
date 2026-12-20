"""The official PURL test suite (purl-spec tests/, vendored in tests/spec)."""

from __future__ import annotations

import json
import pathlib

import pytest

from purl_ecma427 import PurlError, build, parse

SPEC = pathlib.Path(__file__).parent / "spec"
CASES = [
    (f"{path.stem}:{case['test_case_id']}", case)
    for path in sorted(SPEC.rglob("*.json"))
    for case in json.loads(path.read_text("utf-8"))["tests"]
]


def run(case: dict) -> object:
    # The "required" group defines conformance and runs in strict mode; the
    # "recommended" group shows remediations and runs with strict=False.
    kind, given, strict = case["test_type"], case["input"], case["test_group"] == "required"
    if kind == "parse":
        return parse(given, strict=strict).to_dict()
    if kind == "build":
        return str(
            build(
                given["type"],
                given["name"],
                given["namespace"],
                given["version"],
                given["qualifiers"],
                given["subpath"],
                strict=strict,
            )
        )
    return str(parse(given, strict=strict))


def expected_output(case: dict) -> object:
    output = case.get("expected_output")
    if isinstance(output, dict):
        output = dict(output)
        # A qualifier with a null value is the same as no qualifier (spack-002).
        qualifiers = {k: v for k, v in (output.get("qualifiers") or {}).items() if v is not None}
        output["qualifiers"] = qualifiers or None
    return output


def test_suite_size() -> None:
    assert len(CASES) >= 596


def test_maven_014_passes_in_lenient_mode() -> None:
    (case,) = [case for _, case in CASES if case["test_case_id"] == "maven-014"]
    assert parse(case["input"], strict=False).to_dict() == expected_output(case)


# Cases where the suite contradicts itself or the type definitions. Documented
# in the README; this library follows the normative text.
DEVIATIONS = {
    # Required, expects "repositorY_url" to be accepted and lowercased, while the
    # required cases gem-002 and rpm-002 expect "Platform" and "Arch" to be
    # rejected. ECMA-427 5.6.6: a key "shall be composed only of lowercase ASCII
    # letters ..."; strict mode rejects all three, strict=False accepts all three.
    "maven-014",
    # Recommended, expects git names to be lowercased; the git type definition
    # says the namespace and name are case sensitive.
    "git-001",
}


@pytest.mark.parametrize(
    "case",
    [
        pytest.param(case, marks=pytest.mark.xfail(strict=True, reason="suite inconsistency, see DEVIATIONS"))
        if case["test_case_id"] in DEVIATIONS
        else case
        for _, case in CASES
    ],
    ids=[case_id for case_id, _ in CASES],
)
def test_case(case: dict) -> None:
    if case.get("expected_failure"):
        with pytest.raises(PurlError):
            run(case)
    else:
        assert run(case) == expected_output(case)
