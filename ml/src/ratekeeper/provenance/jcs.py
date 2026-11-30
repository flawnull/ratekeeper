r"""RFC 8785 JSON Canonicalization Scheme (JCS).

Our own implementation of https://www.rfc-editor.org/rfc/rfc8785. The rules:

- Objects: members sorted by key, comparing keys as UTF-16 code units
  (section 3.2.3). No whitespace anywhere.
- Strings: escaped exactly as ECMAScript JSON.stringify does: ``\\"``,
  ``\\\\``, ``\\b \\f \\n \\r \\t``, other controls below U+0020 as
  ``\\u00xx`` in lowercase hex; everything else is written as UTF-8
  (section 3.2.2.2).
- Numbers: IEEE 754 doubles written with the ECMAScript Number-to-String
  algorithm (ECMA-262, Number::toString; RFC 8785 section 3.2.2.3).
- Input must be I-JSON (RFC 7493): no lone surrogates, no NaN or infinity.

JSON text is parsed with every number read as a double, as RFC 8785 requires
(section 3.2.2.3), so ``9007199254740993`` reads as ``9007199254740992``. Python
values passed in directly are stricter: an ``int`` that a double cannot hold
exactly is rejected rather than silently rounded.
"""

import json
import math
from decimal import Decimal
from typing import Final

JSONValue = None | bool | int | float | str | list["JSONValue"] | dict[str, "JSONValue"]

# Largest integer magnitude a double represents exactly, so every JSON parser
# reads the same value back (RFC 7493, section 2.2).
MAX_SAFE_INTEGER: Final = 2**53 - 1

# ECMA-262 Number::toString writes plain decimals while the decimal exponent n
# (value = 0.digits * 10**n) satisfies MIN_PLAIN_EXPONENT < n <= MAX_PLAIN_EXPONENT,
# and switches to exponential notation outside that range.
MAX_PLAIN_EXPONENT: Final = 21
MIN_PLAIN_EXPONENT: Final = -6

_SHORT_ESCAPES: Final = {
    '"': '\\"',
    "\\": "\\\\",
    "\b": "\\b",
    "\f": "\\f",
    "\n": "\\n",
    "\r": "\\r",
    "\t": "\\t",
}


class CanonicalizationError(ValueError):
    """The value is not I-JSON, so it has no canonical form."""


def _number(x: float) -> str:
    """ECMAScript Number::toString for a finite double."""
    if math.isnan(x) or math.isinf(x):
        msg = f"{x} is not a JSON number"
        raise CanonicalizationError(msg)
    if x == 0:
        return "0"  # also for -0.0
    if x < 0:
        return "-" + _number(-x)
    # repr gives the shortest digit string that round-trips, which is the
    # "k as small as possible" rule of Number::toString.
    sign, digit_tuple, exponent = Decimal(repr(x)).as_tuple()
    assert sign == 0 and isinstance(exponent, int)  # noqa: PT018 (x > 0, finite)
    digits = "".join(map(str, digit_tuple)).rstrip("0")
    k = len(digits)
    n = len(digit_tuple) + exponent  # x = 0.digits * 10**n
    if k <= n <= MAX_PLAIN_EXPONENT:
        return digits + "0" * (n - k)
    if 0 < n <= MAX_PLAIN_EXPONENT:
        return digits[:n] + "." + digits[n:]
    if MIN_PLAIN_EXPONENT < n <= 0:
        return "0." + "0" * -n + digits
    e = n - 1
    mantissa = digits if k == 1 else digits[0] + "." + digits[1:]
    return f"{mantissa}e{'+' if e >= 0 else '-'}{abs(e)}"


def _string(s: str) -> str:
    out = ['"']
    for ch in s:
        if ch in _SHORT_ESCAPES:
            out.append(_SHORT_ESCAPES[ch])
        elif ch < " ":
            out.append(f"\\u{ord(ch):04x}")
        elif "\ud800" <= ch <= "\udfff":
            msg = f"lone surrogate U+{ord(ch):04X} in {s!r}"
            raise CanonicalizationError(msg)
        else:
            out.append(ch)
    out.append('"')
    return "".join(out)


def _utf16_key(s: str) -> bytes:
    # Big-endian UTF-16 bytes compare in the same order as the code units.
    return s.encode("utf-16-be", "surrogatepass")


def _serialize_array(items: list[object] | tuple[object, ...], out: list[str]) -> None:
    out.append("[")
    for i, item in enumerate(items):
        if i:
            out.append(",")
        _serialize(item, out)
    out.append("]")


def _serialize_object(members: dict[object, object], out: list[str]) -> None:
    keys: list[str] = []
    for key in members:
        if type(key) is not str:
            msg = f"object key {key!r} is not a string"
            raise CanonicalizationError(msg)
        keys.append(key)
    out.append("{")
    for i, key in enumerate(sorted(keys, key=_utf16_key)):
        if i:
            out.append(",")
        out.append(_string(key))
        out.append(":")
        _serialize(members[key], out)
    out.append("}")


def _serialize(value: object, out: list[str]) -> None:
    # Exact type checks: bool is a subclass of int, and numpy scalars and other
    # number-like types must be converted explicitly by the caller.
    match value:
        case None:
            out.append("null")
        case bool():
            out.append("true" if value else "false")
        case int() if type(value) is int:
            if abs(value) > MAX_SAFE_INTEGER:
                msg = f"integer {value} is not exactly representable as a double"
                raise CanonicalizationError(msg)
            out.append(_number(float(value)))
        case float() if type(value) is float:
            out.append(_number(value))
        case str() if type(value) is str:
            out.append(_string(value))
        case list() | tuple() if type(value) in (list, tuple):
            _serialize_array(value, out)
        case dict() if type(value) is dict:
            _serialize_object(value, out)
        case _:
            msg = f"{type(value).__name__} is not a JSON type"
            raise CanonicalizationError(msg)


def canonicalize(value: object) -> bytes:
    """Return the RFC 8785 canonical UTF-8 encoding of a JSON value."""
    out: list[str] = []
    _serialize(value, out)
    return "".join(out).encode("utf-8")


def _reject_constant(name: str) -> float:
    msg = f"{name} is not valid JSON"
    raise CanonicalizationError(msg)


def parse_json(text: str) -> object:
    """Parse JSON text with every number read as a double, as RFC 8785 requires."""
    return json.loads(text, parse_int=float, parse_constant=_reject_constant)


def canonicalize_json_text(text: str) -> bytes:
    """Canonicalize JSON text; the form other languages implement from the golden vectors."""
    return canonicalize(parse_json(text))
