import re

_STOPWORDS = frozenset(
    "a an and any are as at be been but by can cannot could did do does for from get got had has have "
    "hello help hi how i if in into is it its me my need not of on or our please should so thanks that "
    "the their them then there they this to us was we were what when where which who why will with "
    "would you your".split()
)


def _stem(token: str) -> str:
    # Deliberately crude: enough to match refund/refunds and book/booking
    # without adding a stemming dependency.
    for suffix in ("ing", "ed", "es", "s"):
        if token.endswith(suffix) and len(token) - len(suffix) >= 3 and not token.endswith("ss"):
            return token[: -len(suffix)]
    return token


def tokenize(text: str) -> list[str]:
    return [_stem(t) for t in re.findall(r"[a-z0-9]+", text.lower()) if t not in _STOPWORDS]


def sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+", text) if s.strip()]
