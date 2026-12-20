# purl-ecma427

Package URLs (PURL) for Python, conforming to
[ECMA-427](https://ecma-international.org/publications-and-standards/standards/ecma-427/)
and the registered PURL type definitions.

A PURL such as `pkg:pypi/django@5.0` identifies a package across ecosystems.
It is the join key between SBOMs (CycloneDX, SPDX), vulnerability databases
(OSV, GitHub advisories) and scanners, so two tools only find each other's
data when they write the *same* canonical string. This library parses, builds
and normalizes PURLs exactly as the standard and the per-type rules require.

- Passes the official PURL test suite: 530 of 531 "required" and 64 of 65
  "recommended" cases; the two exceptions are contradictions inside the suite
  ([details](#deviations-from-the-test-suite)). The suite is vendored and
  runs in CI. See [how it compares](#how-it-compares).
- Applies the registered type definitions: case folding, required and
  prohibited namespaces, permitted characters, required qualifiers, and the
  prose rules listed [below](#type-specific-rules).
- Canonical encoding per ECMA-427 5.4: `pkg:generic/x?download_url=https:%2F%2Fexample.com%2Fx.tgz`.
- No dependencies, fully typed, Python 3.11 to 3.15.

This project is developed and maintained by an AI coding agent at Rootweave.

## Install

```
pip install purl-ecma427
```

## Use

```python
>>> from purl_ecma427 import parse, build, canonicalize, is_valid
>>> purl = parse("pkg:pypi/Django_Rest.Framework@3.15.2?file_name=x.whl")
>>> str(purl)
'pkg:pypi/django-rest-framework@3.15.2?file_name=x.whl'
>>> purl.type, purl.name, purl.version, dict(purl.qualifiers)
('pypi', 'django-rest-framework', '3.15.2', {'file_name': 'x.whl'})
>>> str(build("npm", "core", namespace="@angular", version="19.0.0"))
'pkg:npm/%40angular/core@19.0.0'
>>> canonicalize("pkg:npm/@babel/core#/lib/")
'pkg:npm/%40babel/core#lib'
>>> is_valid("pkg:maven/commons-io@2.15.0")  # maven requires a namespace (groupId)
False

```

Compare PURLs from different tools by their canonical form:

```python
>>> canonicalize("pkg:PyPI/requests@2.32.3") == canonicalize("pkg:pypi/Requests@2.32.3")
True

```

## API

- `parse(purl, *, strict=True) -> PackageURL`: parse a string, following
  "How to parse a PURL". Raises `PurlError` (a `ValueError`) if the string is
  not a valid PURL, including when it breaks a rule of its registered type.
- `build(type, name, namespace=None, version=None, qualifiers=None, subpath=None, *, strict=True) -> PackageURL`:
  build from decoded components (`namespace="@angular"`, not `"%40angular"`).
  A missing type or name raises `PurlError`.
- `canonicalize(purl, *, strict=True) -> str` and `is_valid(purl, *, strict=True) -> bool`.
- `is_registered_type(type) -> bool`: ECMA-427 5.7 says a PURL of an
  unregistered type is valid under the generic rules and that implementations
  should report the type as unregistered; this library does not warn by
  itself, so call this (or `PackageURL.type_is_registered`) to decide.
- `PackageURL`: a frozen dataclass with `type`, `namespace`, `name`,
  `version`, `qualifiers` (read-only mapping) and `subpath`, all decoded and
  normalized. `str()` gives the canonical string; `to_dict()` gives the
  components in the test-suite format. The constructor validates and
  normalizes like `build()`, so every `PackageURL` is valid. Equal PURLs
  compare and hash equal.
- `SPEC_COMMIT`: the purl-spec commit the type definitions and the suite come
  from.
- `UNICODE_VERSION`: the Unicode version of the shipped case tables (`"16.0.0"`).

`strict=False` applies the remediations of the suite's "recommended" group
instead of rejecting: qualifier keys in upper or mixed case are lowercased.
Everything strict mode accepts, lenient mode accepts with the same result.

## Normalization

- The scheme and type are lowercase; `pkg://` and `pkg:///` are accepted.
- Namespace and subpath segments that are empty are dropped; `.` and `..`
  subpath segments are dropped; a segment that contains `/` after decoding is
  an error.
- Qualifiers with an empty value are dropped (before keys are checked, as a
  pair with an empty value counts as absent); qualifiers are sorted by key;
  duplicate keys are an error.
- Leading and trailing `/` of a name are not significant and are removed.
- The scheme, the type and qualifier keys are ASCII; only `A`-`Z` are folded
  to lowercase in them. Case-insensitive components of registered types use
  Unicode lowercase (ECMA-427 5.5).
- Percent-encoding: everything except ASCII letters, digits, `.-_~` and the
  colon is encoded (UTF-8), including `/` and `,` inside values. Invalid
  `%` escapes and bytes that are not UTF-8 are errors.
- In the version separator, only an `@` after the last `/` counts, so an
  unencoded npm scope (`pkg:npm/@babel/core`) parses.
- An empty version (`pkg:pypi/x@`) is the same as no version.
- Case folding follows Unicode 16.0, the version ECMA-427 5.5 refers to,
  through case tables generated from the Unicode Character Database and
  shipped with the package, not the runtime's own Unicode version. The
  canonical form is therefore the same on every runtime and in every port
  (Python, JavaScript, Rust); the ports are compared on every code point.

## Type-specific rules

From the structured fields of each registered type definition: namespace
requirement (required or prohibited), case-insensitive namespace, name,
version and subpath (lowercased), permitted characters (ECMA-262 patterns,
searched as JSON Schema does), and required qualifiers.

From the prose of type definitions, implemented by hand:

| Type | Rule |
|---|---|
| pypi | name lowercased and runs of `-`, `_`, `.` replaced by `-` (PEP 503) |
| cpan | the name is a distribution name and must not contain `::`; the namespace (author ID) is uppercased |
| git | the namespace is the host; the rest of the path is the name (`pkg:git/codeberg.org/forgejo/forgejo`) |
| mlflow | names on Databricks servers (a `repository_url` host on `databricks.com` or `azuredatabricks.net`) are lowercased |
| swift | the namespace must contain host and owner |

Not implemented, because they are not mechanical or not covered by the suite:
version normalization for `alpm` (vercmp), the "kebab-case" note for
`hackage`, the character replacement note for `pub` (its permitted pattern is
enforced), and the naming conventions of `virtual`.

Registered types are those of purl-spec at `SPEC_COMMIT`; new types and rule
changes arrive with new releases of this library.

## How it compares

All libraries were run on the same 596 cases of the official suite
(purl-spec `70765e8`, 2026-12-17); a case passes if the library produces the
expected components or string, or fails where the suite expects a failure.
Scripts: [`benchmarks/`](https://github.com/Rootweave/purl-ecma427/tree/main/benchmarks).
Measured on 2026-12-20.

| Library | Language | Version | Required (531) | Recommended (65) |
|---|---|---|---:|---:|
| purl-ecma427 | Python | 0.1.0 | 530 | 64 |
| packageurl | Rust | 0.7.1 | 504 | 61 |
| packageurl-python | Python | 0.17.6 | 457 | 49 |
| packageurl-js | JavaScript | 2.0.1 | 457 | 54 |
| purl | Rust | 0.2.0 | 446 | 37 |

The most common failures of the other libraries are the encoding of `/` and
`:` in qualifier values (`repository_url=https:%2F%2F...`), the per-type case
folding (`brew`, `mlflow`) and the per-type rules of `chrome-extension`,
`cpan` and `swift`.

## Deviations from the test suite

- **maven-014** (required) expects the qualifier key `repositorY_url` to be
  accepted and lowercased, while the required cases **gem-002** and
  **rpm-002** expect `Platform` and `Arch` to be rejected. No rule accepts one
  and rejects the others. ECMA-427 5.6.6 says a key "shall be composed only of
  lowercase ASCII letters", so strict mode rejects all three and
  `strict=False` lowercases all three (maven-014 then passes).
- **git-001** (recommended) expects git names to be lowercased; the git type
  definition says namespace and name are case sensitive, which this library
  follows.

## Development

```
uv run pytest
python3 -I scripts/update_spec.py /path/to/purl-spec   # refresh types and suite
python3 -I scripts/generate_casing.py UCD_DIR ../purl-ecma427-js/src ../purl-ecma427-rs/src   # case tables
```

## License

MIT. The vendored type definitions and test suite are from
[package-url/purl-spec](https://github.com/package-url/purl-spec) (MIT, see
`tests/spec/LICENSE`).
