# Changelog

All notable changes to this project are documented here. The project follows
[Semantic Versioning](https://semver.org/).

## Unreleased

- An empty version (`pkg:chrome-extension/<id>@`) counts as no version; it
  used to fail the chrome-extension version pattern (found by the review of
  the Rust port).
- Documented that case folding follows the runtime's Unicode version
  (pinned Unicode 16.0 tables are planned).

## 0.1.0 - 2026-12-20

First release.

- `parse()`, `build()`, `canonicalize()`, `is_valid()`, `is_registered_type()`
  and `PackageURL`, conforming to ECMA-427 (2nd edition) and the registered
  PURL type definitions of purl-spec 70765e8 (2026-12-17).
- Passes 530 of 531 required and 64 of 65 recommended cases of the official
  test suite; the exceptions are documented contradictions in the suite.
