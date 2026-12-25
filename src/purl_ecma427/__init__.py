"""Package URLs (PURL) as standardized in ECMA-427, with the registered type definitions.

>>> from purl_ecma427 import parse, build
>>> purl = parse("pkg:pypi/Django_Rest.Framework@3.15.2")
>>> str(purl)
'pkg:pypi/django-rest-framework@3.15.2'
>>> str(build("npm", "core", namespace="@angular", version="19.0.0"))
'pkg:npm/%40angular/core@19.0.0'
"""

from __future__ import annotations

from ._casing import UNICODE_VERSION
from ._core import PackageURL, PurlError, build, canonicalize, is_registered_type, is_valid, parse
from ._types import SPEC_COMMIT

__all__ = [
    "SPEC_COMMIT",
    "UNICODE_VERSION",
    "PackageURL",
    "PurlError",
    "build",
    "canonicalize",
    "is_registered_type",
    "is_valid",
    "parse",
]

__version__ = "0.1.2"
