import re

_PAID = re.compile(
    r"sponsored by|sponsoring this|thanks to .{1,40} for sponsor|this video (?:is|was) sponsored"
    r"|paid (?:promotion|partnership)|in partnership with|(?<!\w)#ad\b|#sponsored\b", re.I)
_DENIED = re.compile(
    r"not (?:a )?sponsored|(?:isn.t|wasn.t) (?:a )?sponsored|no(?:t a)? paid (?:promotion|partnership)|no sponsor", re.I)


def is_paid(description: str | None) -> bool:
    """True when the creator's own description discloses a paid post. Undisclosed ads are missed."""
    d = description or ""
    return bool(_PAID.search(d)) and not _DENIED.search(d)
