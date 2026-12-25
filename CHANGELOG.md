# Changelog

All notable changes to this project are documented here. The project follows
[Semantic Versioning](https://semver.org/).

## 0.1.2 - 2026-12-25

- Registered types of purl-spec 7c32581 (2026-12-23): the new `nix` type
  (namespace lowercased, name case-sensitive; qualifiers `flakeref`, `commit`,
  `system`, `output`). The official suite's 17 nix cases pass.

## 0.1.1 - 2026-12-20

- Case folding now uses Unicode 16.0 case tables shipped with the package
  (ECMA-427 5.5), so canonical strings no longer depend on the runtime's
  Unicode version (found by the review of the Rust port; about 75 code points,
  such as U+A7CC and U+019B, and final-sigma contexts next to them, differed).
  `UNICODE_VERSION` names the version.
- An empty version (`pkg:chrome-extension/<id>@`) counts as no version; it
  used to fail the chrome-extension version pattern.

## 0.1.0 - 2026-12-20

First release.

- `parse()`, `build()`, `canonicalize()`, `is_valid()`, `is_registered_type()`
  and `PackageURL`, conforming to ECMA-427 (2nd edition) and the registered
  PURL type definitions of purl-spec 70765e8 (2026-12-17).
- Passes 530 of 531 required and 64 of 65 recommended cases of the official
  test suite; the exceptions are documented contradictions in the suite.
