"""Score Python PURL libraries on the official test suite (tests/spec).

Run from the repository root:
    uv run --with packageurl-python python benchmarks/compare_python.py

For every case: parse (string -> components), build (components -> string) or
validate (string -> canonical string), or an expected failure. A qualifier with a
null value in an expected output counts as absent. Results are reported per test
group: "required" (conformance with ECMA-427) and "recommended".
"""

from __future__ import annotations

import json
import pathlib
import sys
from collections.abc import Callable
from importlib import metadata

ROOT = pathlib.Path(__file__).resolve().parent.parent
CASES = [
    c for p in sorted((ROOT / "tests" / "spec").rglob("*.json")) for c in json.loads(p.read_text("utf-8"))["tests"]
]


def ours(case: dict) -> object:
    sys.path.insert(0, str(ROOT / "src"))
    from purl_ecma427 import build, parse

    strict = case["test_group"] == "required"
    kind, given = case["test_type"], case["input"]
    if kind == "parse":
        return parse(given, strict=strict).to_dict()
    if kind == "build":
        args = [given[k] for k in ("type", "name", "namespace", "version", "qualifiers", "subpath")]
        return str(build(*args, strict=strict))
    return str(parse(given, strict=strict))


def packageurl_python(case: dict) -> object:
    from packageurl import PackageURL

    kind, given = case["test_type"], case["input"]
    if kind == "parse":
        p = PackageURL.from_string(given)
        return {
            "type": p.type,
            "namespace": p.namespace,
            "name": p.name,
            "version": p.version,
            "qualifiers": dict(p.qualifiers) or None,
            "subpath": p.subpath,
        }
    if kind == "build":
        return PackageURL(**given).to_string()
    return PackageURL.from_string(given).to_string()


def expected(case: dict) -> object:
    output = case.get("expected_output")
    if isinstance(output, dict):
        output = dict(output)
        qualifiers = {k: v for k, v in (output.get("qualifiers") or {}).items() if v is not None}
        output["qualifiers"] = qualifiers or None
    return output


def score(func: Callable[[dict], object]) -> dict[str, list[int]]:
    result: dict[str, list[int]] = {"required": [0, 0], "recommended": [0, 0]}
    for case in CASES:
        try:
            got, failed = func(case), False
        except Exception:  # noqa: BLE001 - any exception counts as a failure to process
            got, failed = None, True
        ok = failed if case.get("expected_failure") else (not failed and got == expected(case))
        result[case["test_group"]][0] += ok
        result[case["test_group"]][1] += 1
    return result


def main() -> None:
    commit = (ROOT / "tests" / "spec" / "SPEC_COMMIT").read_text().strip()
    print(f"purl-spec {commit[:12]}: {len(CASES)} cases\n")
    print("| Library | Version | Required | Recommended |")
    print("|---|---|---:|---:|")
    for label, dist, func in (
        ("purl-ecma427", "purl-ecma427", ours),
        ("packageurl-python", "packageurl-python", packageurl_python),
    ):
        try:
            version = metadata.version(dist)
        except metadata.PackageNotFoundError:
            version = "source" if func is ours else "not installed"
            if func is not ours:
                print(f"| {label} | not installed | | |")
                continue
        r = score(func)
        required, recommended = r["required"], r["recommended"]
        print(f"| {label} | {version} | {required[0]}/{required[1]} | {recommended[0]}/{recommended[1]} |")


if __name__ == "__main__":
    main()
